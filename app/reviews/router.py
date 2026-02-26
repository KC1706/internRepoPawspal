from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List
from uuid import UUID

from app.config.database import get_db
from app.core.dependencies import get_current_user
from app.reviews import models, schemas
from app.appointments.models import Appointment
from app.authentication.models import UsersRegistration
from app.service_providers.models import ServiceProvider
from app.utils.notifications import notify_sp_new_review
from app.utils.s3.s3_upload import S3_Upload_Service
from app.config.settings import settings
import logging

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/reviews",
    tags=["Reviews"],
    responses={404: {"description": "Not found"}},
)

@router.post("/", response_model=schemas.ReviewOut)
def create_review(
    review_data: schemas.ReviewCreate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    🌟 **Submit Review**: Leave a review for a completed service appointment.
    - **Dual-Sync**: Automatically updates both the Service Provider's and Category's average ratings.
    - **Notifications**: Triggers real-time alerts for the Service Provider and Platform Administrators.
    - **Validation**: Ensures the appointment exists and belongs to the user.
    """
    user_id = current_user.get("user_id") if isinstance(current_user, dict) else current_user.user_id
    
    # 1. Verify Appointment
    appointment = db.query(Appointment).filter(Appointment.id == review_data.appointment_id).first()
    if not appointment:
        raise HTTPException(status_code=404, detail="Appointment not found")
        
    # 2. Check Permissions (Must be Owner)
    if str(appointment.ownerId) != str(user_id):
        raise HTTPException(status_code=403, detail="You can only review your own appointments")
        
    # 3. Check Status (Must be Completed)
    if appointment.status.value != "completed":
        raise HTTPException(status_code=400, detail="Only completed appointments can be reviewed")

    # 4. Check if already reviewed
    existing_review = db.query(models.Review).filter(models.Review.appointment_id == review_data.appointment_id).first()
    if existing_review:
        raise HTTPException(status_code=400, detail="You have already reviewed this appointment")

    # 5. Create Review
    new_review = models.Review(
        appointment_id=review_data.appointment_id,
        owner_id=appointment.ownerId,
        provider_id=appointment.providerId,
        rating=review_data.rating,
        review=review_data.review
    )
    db.add(new_review)
    db.commit()
    db.refresh(new_review)
    
    # 6. Enrich Response
    response = schemas.ReviewOut.model_validate(new_review)
    
    # Fetch owner details for completeness
    owner = db.query(UsersRegistration).filter(UsersRegistration.user_id == new_review.owner_id).first()
    if owner:
        response.owner_name = owner.name
        
        # Handle Profile Image with CloudFront prefixing
        if owner.profile_image_path:
             if owner.profile_image_path.startswith("http"):
                 response.profile_image_path = owner.profile_image_path
             else:
                clean_path = owner.profile_image_path.lstrip('/')
                response.profile_image_path = f"{settings.CLOUDFRONT_BASE_URL}/{clean_path}"

    # Fetch provider details
    provider_user = db.query(UsersRegistration).filter(UsersRegistration.user_id == appointment.providerId).first()
    if provider_user:
        response.provider_name = provider_user.name
        
    # 7. Update SP and Category Ratings (Denormalization Sync)
    try:
        from app.service_providers.models import ServiceProvider
        from app.category.models import Category
        from app.services.models import Service
        
        # 7a. Sync Service Provider stats
        sp_stats = db.query(
            func.avg(models.Review.rating).label("avg_rating"),
            func.count(models.Review.id).label("total_count")
        ).filter(models.Review.provider_id == appointment.providerId).first()
        
        provider = db.query(ServiceProvider).filter(ServiceProvider.sp_id == appointment.providerId).first()
        if provider:
            provider.average_rating = round(float(sp_stats.avg_rating), 1) if sp_stats.avg_rating else 0.0
            provider.total_reviews = int(sp_stats.total_count) if sp_stats.total_count else 0
            
            # 7b. Sync Category stats for all Categories this SP belongs to
            # Get all unique categories for this provider
            category_ids = db.query(Service.category_id).filter(
                Service.service_provider_id == appointment.providerId,
                Service.category_id.isnot(None)
            ).distinct().all()
            
            for (cat_id,) in category_ids:
                # Calculate category stats: average rating of all reviews for all providers in this category
                # Logic: Reviews -> Appointment -> Provider -> Service -> Category
                cat_stats = db.query(
                    func.avg(models.Review.rating).label("avg_rating"),
                    func.count(models.Review.id).label("total_count")
                ).join(
                    ServiceProvider, models.Review.provider_id == ServiceProvider.sp_id
                ).join(
                    Service, ServiceProvider.sp_id == Service.service_provider_id
                ).filter(
                    Service.category_id == cat_id
                ).first()
                
                category = db.query(Category).filter(Category.category_id == cat_id).first()
                if category:
                    category.average_rating = round(float(cat_stats.avg_rating), 1) if cat_stats.avg_rating else 0.0
                    category.total_reviews = int(cat_stats.total_count) if cat_stats.total_count else 0
            
            db.commit()
    except Exception as e:
        logger.error(f"Failed to sync ratings: {e}")

    # 8. Notify Service Provider and Admin
    try:
        from app.utils.notifications import send_admin_notification_task
        
        po_name = owner.name if owner else "A Pet Owner"
        
        # Notify SP
        notify_sp_new_review(
            db=db,
            provider_id=appointment.providerId,
            po_name=po_name,
            rating=review_data.rating,
            review_id=new_review.id
        )
        
        # Notify Admins (Background Task)
        send_admin_notification_task(
            title="🌟 New Review Posted",
            body=f"{po_name} gave {review_data.rating} stars to {provider_user.name if provider_user else 'a provider'}.",
            data={
                "review_id": str(new_review.id),
                "provider_id": str(appointment.providerId),
                "screen": "admin_review_list",
                "type": "new_review"
            }
        )
    except Exception as e:
        logger.error(f"Failed to send notifications: {e}")


    return response

@router.get(
    "/my",
    response_model=List[schemas.MyReviewOut],
    status_code=status.HTTP_200_OK,
    summary="Get My Reviews",
    description="Fetches all reviews submitted by the currently logged-in Pet Owner.",
    responses={
        200: {
            "description": "Successfully retrieved reviews",
            "content": {
                "application/json": {
                    "example": [
                        {
                            "id": "550e8400-e29b-41d4-a716-446655440000",
                            "appointment_id": "550e8400-e29b-41d4-a716-446655440001",
                            "provider_id": "550e8400-e29b-41d4-a716-446655440003",
                            "rating": 5,
                            "review": "Great service!",
                            "created_at": "2024-02-04T12:00:00Z",
                            "provider_name": "Paws Care Clinic",
                            "provider_image": "https://cloudfront.net/profiles/clinic.jpg"
                        }
                    ]
                }
            },
        },
    },
)
def get_my_reviews(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Get all reviews submitted by the current user.
    """
    user_id = current_user.get("user_id") if isinstance(current_user, dict) else current_user.user_id

    # Query reviews for this user, joining with Provider's UserRegistration to get name/image
    reviews_query = db.query(
        models.Review,
        UsersRegistration.name.label("provider_name"),
        UsersRegistration.profile_image_path.label("provider_image")
    ).join(
        UsersRegistration, models.Review.provider_id == UsersRegistration.user_id
    ).filter(
        models.Review.owner_id == user_id
    ).order_by(
        models.Review.created_at.desc()
    ).all()

    results = []
    for review, provider_name, provider_image in reviews_query:
        review_out = schemas.MyReviewOut.model_validate(review)
        review_out.provider_name = provider_name or "Unknown Provider"
        
        # Handle Provider Image with CloudFront prefixing
        if provider_image:
            if provider_image.startswith("http"):
                review_out.provider_image = provider_image
            else:
                clean_path = provider_image.lstrip('/')
                review_out.provider_image = f"{settings.CLOUDFRONT_BASE_URL}/{clean_path}"
        else:
            review_out.provider_image = None
            
        results.append(review_out)

    return results


@router.get(
    "/provider/{provider_id}",
    response_model=schemas.ServiceProviderReviewsResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Service Provider Reviews",
    description="Fetches all reviews for a specific service provider, including the average rating, total review count, and enriched reviewer details.",
    responses={
        200: {
            "description": "Successfully retrieved reviews and average rating",
            "content": {
                "application/json": {
                    "example": {
                        "average_rating": 4.8,
                        "total_reviews": 12,
                        "provider_name": "Paws Care Clinic",
                        "provider_image": "https://cloudfront.net/profiles/clinic.jpg",
                        "reviews": [
                            {
                                "id": "550e8400-e29b-41d4-a716-446655440000",
                                "appointment_id": "550e8400-e29b-41d4-a716-446655440001",
                                "owner_id": "550e8400-e29b-41d4-a716-446655440002",
                                "provider_id": "550e8400-e29b-41d4-a716-446655440003",
                                "rating": 5,
                                "review": "Fastest and best service ever!",
                                "created_at": "2024-02-04T17:30:00Z",
                                "owner_name": "Karam",
                                "profile_image_path": "https://cloudfront.net/profiles/user.jpg",
                                "provider_name": "Paws Care Clinic"
                            }
                        ]
                    }
                }
            },
        },
        404: {"description": "Service provider not found or has no reviews"},
    },
)
def get_reviews_by_provider(
    provider_id: UUID,
    db: Session = Depends(get_db)
):
    """
    Get all reviews for a specific Service Provider.
    Includes Pet Owner name, profile image from UsersRegistration, and calculated average rating.
    """
    # 1. Calculate Aggregates (Average Rating and Total Count)
    stats = db.query(
        func.avg(models.Review.rating).label("avg_rating"),
        func.count(models.Review.id).label("total_count")
    ).filter(models.Review.provider_id == provider_id).first()

    avg_rating = round(float(stats.avg_rating), 1) if stats and stats.avg_rating else 0.0
    total_reviews = stats.total_count if stats else 0

    # 2. Fetch Provider Details for Response Root
    provider_user = db.query(UsersRegistration).filter(UsersRegistration.user_id == provider_id).first()
    provider_name = provider_user.name if provider_user else "Unknown Provider"
    provider_image = None
    if provider_user and provider_user.profile_image_path:
        if provider_user.profile_image_path.startswith("http"):
            provider_image = provider_user.profile_image_path
        else:
            clean_path = provider_user.profile_image_path.lstrip('/')
            provider_image = f"{settings.CLOUDFRONT_BASE_URL}/{clean_path}"

    # 3. Fetch Reviews with Joined Owner Details (Avoid N+1)
    reviews_query = db.query(
        models.Review,
        UsersRegistration.name.label("owner_name"),
        UsersRegistration.profile_image_path.label("po_profile_image")
    ).outerjoin(
        UsersRegistration, models.Review.owner_id == UsersRegistration.user_id
    ).filter(
        models.Review.provider_id == provider_id
    ).order_by(
        models.Review.created_at.desc()
    ).all()

    results = []
    for review, owner_name, po_image in reviews_query:
        review_out = schemas.ReviewOut.model_validate(review)
        review_out.owner_name = owner_name or "Unknown User"
        
        # Handle Owner Profile Image (PO Image) with CloudFront prefixing
        if po_image:
            if po_image.startswith("http"):
                review_out.profile_image_path = po_image
            else:
                clean_path = po_image.lstrip('/')
                review_out.profile_image_path = f"{settings.CLOUDFRONT_BASE_URL}/{clean_path}"
        else:
            review_out.profile_image_path = None

        # Set provider name for consistency
        review_out.provider_name = provider_name
        
        results.append(review_out)

    return schemas.ServiceProviderReviewsResponse(
        average_rating=avg_rating,
        total_reviews=total_reviews,
        provider_name=provider_name,
        provider_image=provider_image,
        reviews=results
    )
