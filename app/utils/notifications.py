"""
Firebase Cloud Messaging (FCM) Push Notification Service

This module provides functions to send push notifications via Firebase.
"""
import logging
from typing import Optional, List
from uuid import UUID
from sqlalchemy.orm import Session
from firebase_admin import messaging
from firebase_admin.exceptions import FirebaseError

from app.notifications.models import Notification
from app.authentication.models import UsersRegistration
from app.config.database import SessionLocal

logger = logging.getLogger(__name__)


def send_push_notification(
    token: str,
    title: str,
    body: str,
    data: Optional[dict] = None,
    image_url: Optional[str] = None,
    badge: Optional[int] = None
) -> Optional[str]:
    """
    Send a high-priority push notification with rich UI features for Android/iOS.
    """
    if not token:
        logger.warning("Cannot send notification: No FCM token provided")
        return None
    
    try:
        # Standard notification object
        notification = messaging.Notification(
            title=title,
            body=body,
            image=image_url
        )
        
        # Android specific configuration (UI/UX perfection)
        android_config = messaging.AndroidConfig(
            priority='high',
            notification=messaging.AndroidNotification(
                sound='default',
                click_action='FLUTTER_NOTIFICATION_CLICK', # Essential for deep links in Flutter
                icon='stock_ticker_update', # Reference your app's icon resource
                color='#FF5722', # Brand color
                channel_id='high_importance_channel' # High priority channel
            )
        )
        
        # iOS specific configuration
        apns_config = messaging.APNSConfig(
            payload=messaging.APNSPayload(
                aps=messaging.Aps(
                    sound='default',
                    badge=badge,
                    content_available=True
                )
            )
        )
        
        message = messaging.Message(
            notification=notification,
            data=data or {},
            token=token,
            android=android_config,
            apns=apns_config
        )
        
        response = messaging.send(message)
        logger.info(f"Push notification sent successfully: {response}")
        return response
        
    except messaging.UnregisteredError:
        logger.warning(f"FCM token is invalid or unregistered: {token[:20]}...")
        return None
    except FirebaseError as e:
        logger.error(f"Firebase error sending notification: {e}")
        return None
    except Exception as e:
        logger.error(f"Unexpected error sending notification: {e}")
        return None


def create_and_send_notification(
    db: Session,
    user_id: UUID,
    title: str,
    body: str,
    data: Optional[dict] = None,
    image_url: Optional[str] = None
) -> Optional[str]:
    """
    Create a notification record in the DB and send a push notification.
    """
    # 1. Create DB record
    db_notification = Notification(
        user_id=user_id,
        title=title,
        body=body,
        data=data
    )
    db.add(db_notification)
    db.commit() # Commit to get ID and ensure persistence
    
    # 2. Fetch User's FCM Token
    user = db.query(UsersRegistration).filter(UsersRegistration.user_id == user_id).first()
    if not user or not user.fcm_token:
        logger.warning(f"User {user_id} has no FCM token. Notification saved to DB but not pushed.")
        return None
        
    # 3. Send Push Notification
    return send_push_notification(
        token=user.fcm_token,
        title=title,
        body=body,
        data=data,
        image_url=image_url
    )


def send_push_to_multiple(
    tokens: List[str],
    title: str,
    body: str,
    data: Optional[dict] = None
) -> dict:
    """
    Send push notification to multiple devices with optimized multicast.
    """
    if not tokens:
        logger.warning("Cannot send notifications: No FCM tokens provided")
        return {"success_count": 0, "failure_count": 0}
    
    valid_tokens = [t for t in tokens if t]
    if not valid_tokens:
        return {"success_count": 0, "failure_count": 0}
    
    try:
        # Note: Multicast doesn't support full Android/APNS config per message in the same way,
        # but we can send rich notifications to topics or via send_each.
        # For simplicity and performance, we'll use a multicast message.
        message = messaging.MulticastMessage(
            notification=messaging.Notification(title=title, body=body),
            data=data or {},
            tokens=valid_tokens
        )
        
        response = messaging.send_each_for_multicast(message)
        logger.info(f"Multicast sent: {response.success_count} success, {response.failure_count} failed")
        
        return {
            "success_count": response.success_count,
            "failure_count": response.failure_count
        }
        
    except FirebaseError as e:
        logger.error(f"Firebase error sending multicast: {e}")
        return {"success_count": 0, "failure_count": len(valid_tokens)}
    except Exception as e:
        logger.error(f"Unexpected error sending multicast: {e}")
        return {"success_count": 0, "failure_count": len(valid_tokens)}


# ==================== UI/UX Optimized Templates ====================

def notify_sp_new_appointment(
    db: Session, 
    user_id: UUID, 
    appointment_id: str, 
    owner_id: str, 
    pet_id: str, 
    owner_name: str, 
    pet_name: str, 
    pet_breed: str, 
    pet_image: str,
    pet_gender: str,
    pet_dob: str,
    pet_weight: str,
    pet_temperament: str,
    pet_color: str,
    pet_species: str,
    pet_age: str,
    service_name: str, 
    date_text: str, 
    raw_date: str
) -> Optional[str]:
    """Notify Service Provider about a new appointment request."""
    return create_and_send_notification(
        db=db,
        user_id=user_id,
        title="✨ New Booking Request!",
        body=f"🐾 {owner_name} wants to book {service_name} for {pet_name} on {date_text}.",
        data={
            "appointment_id": str(appointment_id),
            "owner_id": str(owner_id),
            "pet_id": str(pet_id),
            "owner_name": owner_name,
            "pet_name": pet_name,
            "pet_breed": pet_breed or "",
            "pet_image": pet_image or "",
            "pet_gender": pet_gender or "",
            "pet_dob": pet_dob or "",
            "pet_weight": str(pet_weight) if pet_weight else "",
            "pet_temperament": pet_temperament or "",
            "pet_color": pet_color or "",
            "pet_species": pet_species or "",
            "pet_age": str(pet_age) if pet_age else "",
            "service_name": service_name,
            "raw_date": raw_date,
            "click_action": "FLUTTER_NOTIFICATION_CLICK",
            "screen": "appointment_details",
            "type": "new_appointment"
        }
    )


def notify_po_appointment_confirmed(db: Session, user_id: UUID, appointment_id: str, provider_id: str, sp_name: str, service_name: str, date_text: str, raw_date: str) -> Optional[str]:
    """Notify Pet Owner that their appointment was confirmed."""
    return create_and_send_notification(
        db=db,
        user_id=user_id,
        title="✅ Booking Confirmed!",
        body=f"📅 Great news! Your {service_name} with {sp_name} is confirmed for {date_text}.",
        data={
            "appointment_id": str(appointment_id),
            "provider_id": str(provider_id),
            "service_name": service_name,
            "raw_date": raw_date,
            "click_action": "FLUTTER_NOTIFICATION_CLICK",
            "screen": "appointment_details",
            "type": "appointment_confirmed"
        }
    )


def notify_po_appointment_cancelled(db: Session, user_id: UUID, appointment_id: str, provider_id: str, sp_name: str, service_name: str, raw_date: str, reason: Optional[str] = None) -> Optional[str]:
    """Notify Pet Owner that their appointment was cancelled."""
    body = f"😔 Your appointment with {sp_name} was cancelled."
    if reason:
        body += f" Reason: {reason}"
    
    return create_and_send_notification(
        db=db,
        user_id=user_id,
        title="⚠️ Appointment Update",
        body=body,
        data={
            "appointment_id": str(appointment_id),
            "provider_id": str(provider_id),
            "service_name": service_name,
            "raw_date": raw_date,
            "click_action": "FLUTTER_NOTIFICATION_CLICK",
            "screen": "appointment_list",
            "type": "appointment_cancelled"
        }
    )


def notify_po_appointment_completed(db: Session, user_id: UUID, appointment_id: str, provider_id: str, sp_name: str, service_name: str, raw_date: str) -> Optional[str]:
    """Notify Pet Owner that their appointment was completed."""
    return create_and_send_notification(
        db=db,
        user_id=user_id,
        title="🎉 Service Completed!",
        body=f"Appointment completed with {sp_name}. Please rate this SP and leave a review.",
        data={
            "appointment_id": str(appointment_id),
            "provider_id": str(provider_id),
            "service_name": service_name,
            "raw_date": raw_date,
            "click_action": "FLUTTER_NOTIFICATION_CLICK",
            "screen": "add_review",
            "type": "appointment_completed"
        }
    )


def notify_tip_approved(db: Session, user_id: UUID, tip_id: UUID, tip_title: str) -> Optional[str]:
    """Notify user that their tip was approved and published."""
    return create_and_send_notification(
        db=db,
        user_id=user_id,
        title="⭐️ Your Tip is Live!",
        body=f"📝 Congratulations! '{tip_title}' has been approved and published.",
        data={
            "tip_id": str(tip_id),
            "click_action": "FLUTTER_NOTIFICATION_CLICK",
            "screen": "tip_details",
            "type": "tip_approved"
        }
    )


def notify_blog_approved(db: Session, user_id: UUID, blog_id: UUID, blog_title: str) -> Optional[str]:
    """Notify user that their blog was approved and published."""
    return create_and_send_notification(
        db=db,
        user_id=user_id,
        title="🚀 Blog Published!",
        body=f"📰 Your blog '{blog_title}' is now live for everyone to read!",
        data={
            "blog_id": str(blog_id),
            "click_action": "FLUTTER_NOTIFICATION_CLICK",
            "screen": "blog_details",
            "type": "blog_approved"
        }
    )


def notify_admins(
    db: Session,
    title: str,
    body: str,
    data: Optional[dict] = None,
    image_url: Optional[str] = None
):
    """
    Send a push notification to ALL admins and superadmins.
    """
    try:
        # 1. Find all admins with FCM tokens
        admins = db.query(UsersRegistration).filter(
            UsersRegistration.role.in_(["admin", "superadmin"]),
            UsersRegistration.fcm_token.isnot(None)
        ).all()
        
        if not admins:
            logger.info("No admins found to notify.")
            return

        tokens = [admin.fcm_token for admin in admins]
        
        # 2. Create Notification records for History
        notifications = []
        for admin in admins:
            notifications.append(Notification(
                user_id=admin.user_id,
                title=title,
                body=body,
                data=data or {}
            ))
        
        db.bulk_save_objects(notifications)
        db.commit()
        
        # 3. Send Multicast
        send_push_to_multiple(
            tokens=tokens,
            title=title,
            body=body,
            data=data
        )
        logger.info(f"Admin notification sent to {len(tokens)} admins: {title}")

    except Exception as e:
        logger.error(f"Failed to notify admins: {e}")


def send_admin_notification_task(
    title: str,
    body: str,
    data: Optional[dict] = None,
    image_url: Optional[str] = None
):
    """
    Background task wrapper for notify_admins. 
    Creates a fresh DB session to ensure thread safety and non-blocking execution.
    """
    db = SessionLocal()
    try:
        notify_admins(db, title, body, data, image_url)
    except Exception as e:
        logger.error(f"Error in background admin notification: {e}")
    finally:
        db.close()



def notify_sp_approved(db: Session, sp_id: UUID, sp_name: str) -> Optional[str]:
    """Notify Service Provider that their profile has been approved."""
    return create_and_send_notification(
        db=db,
        user_id=sp_id,
        title="🎉 Profile Approved!",
        body=f"Congratulations {sp_name}! Your service provider profile is now live. You can now accept bookings.",
        data={
            "click_action": "FLUTTER_NOTIFICATION_CLICK",
            "screen": "sp_dashboard", # Or whatever the home screen for SP is
            "type": "sp_approved"
        }
    )


def notify_sp_profile_rejected(db: Session, sp_id: UUID, reason: str) -> Optional[str]:
    """Notify Service Provider that their profile was rejected."""
    return create_and_send_notification(
        db=db,
        user_id=sp_id,
        title="⚠️ Profile Update",
        body=f"Your profile submission was not approved. Reason: {reason}",
        data={
            "click_action": "FLUTTER_NOTIFICATION_CLICK",
            "screen": "sp_profile_edit",
            "type": "sp_rejected"
        }
    )


def notify_sp_appointment_cancelled(
    db: Session, 
    user_id: UUID, 
    appointment_id: str, 
    pet_name: str, 
    date_text: str,
    raw_date: str
) -> Optional[str]:
    """Notify Service Provider that the owner cancelled the booking."""
    return create_and_send_notification(
        db=db,
        user_id=user_id,
        title="❌ Booking Cancelled",
        body=f"The appointment for {pet_name} on {date_text} was cancelled by the owner.",
        data={
            "appointment_id": str(appointment_id),
            "raw_date": raw_date,
            "click_action": "FLUTTER_NOTIFICATION_CLICK",
            "screen": "appointment_list",
            "type": "appointment_cancelled_by_owner"
        }
    )


def notify_admin_new_sp_signup(db: Session, sp_name: str, sp_id: UUID) -> None:
    """Notify Admins about a new Service Provider signup."""
    notify_admins(
        db=db,
        title="👨‍⚕️ New Service Provider",
        body=f"{sp_name} has signed up and is awaiting verification.",
        data={
            "sp_id": str(sp_id),
            "screen": "admin_sp_list",
            "type": "new_sp_signup"
        }
    )


def notify_admin_new_tip(db: Session, user_name: str, tip_title: str, tip_id: UUID) -> None:
    """Notify Admins about a new Tip submission."""
    notify_admins(
        db=db,
        title="💡 New Tip Submitted",
        body=f"{user_name} shared a new tip: '{tip_title}'. pending review.",
        data={
            "tip_id": str(tip_id),
            "screen": "admin_tip_list",
            "type": "new_tip_pending"
        }
    )


def notify_admin_new_contact(db: Session, email: str, subject: str, contact_id: UUID) -> None:
    """Notify Admins about a new Contact Us message."""
    notify_admins(
        db=db,
        title="📬 New Contact Message",
        body=f"Message from {email}: {subject}",
        data={
            "contact_id": str(contact_id),
            "screen": "admin_contact_list",
            "type": "new_contact_message"
        }
    )


def notify_po_adoption_inquiry(
    db: Session, 
    owner_id: UUID, 
    pet_name: str, 
    inquirer_name: str,
    inquiry_id: str
) -> Optional[str]:
    """Notify Pet Owner (or Shelter) about an adoption inquiry."""
    return create_and_send_notification(
        db=db,
        user_id=owner_id,
        title="🏠 New Adoption Inquiry",
        body=f"{inquirer_name} is interested in adopting {pet_name}! Check your messages.",
        data={
            "inquiry_id": inquiry_id,
            "pet_name": pet_name,
            "click_action": "FLUTTER_NOTIFICATION_CLICK",
            "screen": "adoption_inquiries", # Assuming there's a screen or chat for this
            "type": "adoption_inquiry"
        }
    )


def notify_sp_new_review(
    db: Session,
    provider_id: UUID,
    po_name: str,
    rating: int,
    review_id: UUID
) -> Optional[str]:
    """Notify Service Provider that a Pet Owner left a review."""
    return create_and_send_notification(
        db=db,
        user_id=provider_id,
        title="🌟 New Review!",
        body=f"{po_name} has left you a review.",
        data={
            "review_id": str(review_id),
            "rating": str(rating),
            "click_action": "FLUTTER_NOTIFICATION_CLICK",
            "screen": "sp_reviews",
            "type": "new_review"
        }
    )
def notify_admin_new_adoption_post(db: Session, owner_name: str, pet_name: str, post_id: UUID) -> None:
    """Notify Admins about a new Adoption post."""
    notify_admins(
        db=db,
        title="🏠 New Adoption Listing",
        body=f"{owner_name} has listed {pet_name} for adoption.",
        data={
            "post_id": str(post_id),
            "screen": "admin_adoption_list",
            "type": "new_adoption_post"
        }
    )

def notify_admin_new_breeding_entry(db: Session, owner_name: str, pet_name: str, entry_id: UUID) -> None:
    """Notify Admins about a new Breedify entry."""
    notify_admins(
        db=db,
        title="🐶 New Breeding Profile",
        body=f"{owner_name} added a breeding profile for {pet_name}.",
        data={
            "entry_id": str(entry_id),
            "screen": "admin_breedify_list",
            "type": "new_breeding_profile"
        }
    )

def notify_admin_new_marketplace_item(db: Session, sp_name: str, item_name: str, item_id: UUID) -> None:
    """Notify Admins about a new Marketplace item."""
    notify_admins(
        db=db,
        title="🛍️ New Marketplace Item",
        body=f"{sp_name} added a new item: {item_name}.",
        data={
            "item_id": str(item_id),
            "screen": "admin_marketplace_list",
            "type": "new_marketplace_item"
        }
    )
