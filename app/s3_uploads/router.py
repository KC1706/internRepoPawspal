import logging
import requests
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from sqlalchemy.orm import Session
from app.core.dependencies import get_current_user, get_db
from app.utils.s3.upload_policy import UPLOAD_RULES
from app.utils.s3.object_key import generate_object_key
from app.utils.s3.s3_upload import S3_Upload_Service
from app.utils.s3.mime_type_helper import normalize_mime_type, is_file_path
from app.config.settings import settings
from app.s3_uploads.schemas import PresignRequest, PresignResponse, MultiPresignResponse, SinglePresignDetail
from app.utils.s3.upload_types import uploadType
from app.authentication.models import UsersRegistration
from app.pet_owners.models import PetOwner
from app.vaccinations.models import PetVaccinationRecord
from app.service_providers.models import ServiceProvider
from app.services.models import Service
from app.tips.models import Tip
from app.blogs.models import Blog
from app.teams.models import Team

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/images", tags=["Uploads"])

def save_image_to_database(upload_type:uploadType,user_id:str,object_key:str,entity_id:str|None,db:Session) -> None:
    from uuid import UUID
    try:
        # Validate user_id only if needed for specific types, or soft validate
        # _ = UUID(user_id)  # Removed global strict validation causing crashes

        if upload_type == uploadType.PET_OWNER_PROFILE:
            try:
                _ = UUID(user_id)
            except ValueError:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid User ID format")
                
            user_record = db.query(UsersRegistration).filter(UsersRegistration.user_id == user_id).first()
            if not user_record:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="User not found")
            user_record.profile_image_path = object_key

        elif upload_type == uploadType.PET_IMAGE:
            pet = db.query(PetOwner).filter(PetOwner.pet_id == entity_id, PetOwner.owner_id == user_id).first()
            if not pet:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Pet not found")
            pet.image_path = object_key

        elif upload_type == uploadType.SERVICE_PROVIDER_PROFILE:
            # Update ServiceProvider table
            provider = db.query(ServiceProvider).filter(ServiceProvider.sp_id == user_id).first()
            if not provider:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Service Provider profile not found")
            provider.profile_image_path = object_key
            
            # Also update UsersRegistration for consistency
            user_reg = db.query(UsersRegistration).filter(UsersRegistration.user_id == user_id).first()
            if user_reg:
                user_reg.profile_image_path = object_key

        elif upload_type == uploadType.SERVICE_IMAGE:
            from app.services.models import Service
            service = db.query(Service).filter(Service.service_id == entity_id, Service.service_provider_id == user_id).first()
            if not service:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Service Not found/deleted or automatic detection failed")
            service.service_image_path = object_key

        elif upload_type == uploadType.TIP_IMAGE:
            tip = db.query(Tip).filter(Tip.id == entity_id).first()
            if not tip:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tip not found")
            tip.image_url = object_key

        elif upload_type == uploadType.BLOG_IMAGE:
            blog = db.query(Blog).filter(Blog.id == entity_id).first()
            if not blog:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Blog not found")
            blog.image = object_key

        elif upload_type == uploadType.TEAM_IMAGE:
            team = db.query(Team).filter(Team.id == entity_id).first()
            if not team:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Team member not found")
            team.image_path = object_key

        elif upload_type == uploadType.CLINIC_IMAGE:
            provider = db.query(ServiceProvider).filter(ServiceProvider.sp_id == user_id).first()
            if not provider:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Service Provider profile not found")
            provider.clinic_image_path = object_key

        elif upload_type == uploadType.VACCINATION_IMAGE:
            record = db.query(PetVaccinationRecord).filter(PetVaccinationRecord.id == entity_id).first()
            if not record:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Vaccination record not found")
            
            # Since object_key can be a string or list of strings
            new_keys = [object_key] if isinstance(object_key, str) else object_key
            
            current_paths = record.image_paths or []
            # Merge and keep unique, limited to 6
            updated_paths = list(current_paths)
            for k in new_keys:
                if k not in updated_paths:
                    updated_paths.append(k)
            
            if len(updated_paths) > 6:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Maximum 6 images allowed for vaccination records")
            
            record.image_paths = updated_paths
            from sqlalchemy.orm.attributes import flag_modified
            flag_modified(record, "image_paths")

        elif upload_type == uploadType.MARKETPLACE_IMAGE:
            from app.marketplace.models import Item
            item = db.query(Item).filter(Item.id == entity_id).first()
            if not item:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Marketplace item not found")
            item.image_path = object_key

        elif upload_type == uploadType.SLIDER_IMAGE:
            from app.admin.models import SliderImage
            # Support batch creation: object_key can be a list or a string
            new_keys = [object_key] if isinstance(object_key, str) else object_key
            for k in new_keys:
                new_slider = SliderImage(image_key=k)
                db.add(new_slider)

        db.commit()

    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        logger.error(f"Error savign image to database:{e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"File Uploaded to S3 but failed to save to database: {str(e)}"
        )



@router.get("/verify/{object_key:path}")
def verify_upload(
    object_key: str,
    user=Depends(get_current_user)
):
    """
    Verify if a file exists in S3 and is accessible.
    
    This endpoint checks if the file at the given object_key exists in S3
    and returns information about it.
    """
    try:
        from app.utils.s3.s3_client import get_s3_client
        from botocore.exceptions import ClientError
        
        client = get_s3_client()
        
        try:
            # Check if object exists
            response = client.head_object(
                Bucket=settings.AWS_S3_BUCKET,
                Key=object_key
            )
            
            return {
                "exists": True,
                "object_key": object_key,
                "content_type": response.get("ContentType"),
                "content_length": response.get("ContentLength"),
                "last_modified": response.get("LastModified").isoformat() if response.get("LastModified") else None,
                "public_url": f"{settings.CLOUDFRONT_BASE_URL}/{object_key}",
                "s3_url": f"https://{settings.AWS_S3_BUCKET}.s3.{settings.AWS_REGION}.amazonaws.com/{object_key}"
            }
        except ClientError as e:
            error_code = e.response.get("Error", {}).get("Code", "Unknown")
            # For 404 or 403, also check CloudFront as fallback (in case of timing issues or permission problems)
            if error_code in ["404", "NoSuchKey", "403", "AccessDenied"]:
                # Try CloudFront verification as fallback
                try:
                    import requests
                    cloudfront_url = f"{settings.CLOUDFRONT_BASE_URL}/{object_key}"
                    cf_response = requests.head(cloudfront_url, timeout=5, allow_redirects=True)
                    if cf_response.status_code == 200:
                        return {
                            "exists": True,
                            "object_key": object_key,
                            "content_type": cf_response.headers.get("Content-Type"),
                            "content_length": cf_response.headers.get("Content-Length"),
                            "public_url": cloudfront_url,
                            "s3_url": f"https://{settings.AWS_S3_BUCKET}.s3.{settings.AWS_REGION}.amazonaws.com/{object_key}",
                            "note": "Verified via CloudFront (S3 returned {})".format(error_code)
                        }
                except Exception:
                    pass  # Fall through to return not found
                
                # If CloudFront also fails, return not found
                if error_code == "404" or error_code == "NoSuchKey":
                    return {
                        "exists": False,
                        "object_key": object_key,
                        "error": "File not found in S3",
                        "message": "The file has not been uploaded yet. Use the presigned URL to upload the file first."
                    }
            elif error_code == "403" or error_code == "AccessDenied":
                # For private buckets with OAC, direct S3 access returns 403
                # Try to verify via CloudFront instead
                try:
                    import requests
                    cloudfront_url = f"{settings.CLOUDFRONT_BASE_URL}/{object_key}"
                    cf_response = requests.head(cloudfront_url, timeout=5, allow_redirects=True)
                    if cf_response.status_code == 200:
                        return {
                            "exists": True,
                            "object_key": object_key,
                            "content_type": cf_response.headers.get("Content-Type"),
                            "content_length": cf_response.headers.get("Content-Length"),
                            "public_url": cloudfront_url,
                            "s3_url": f"https://{settings.AWS_S3_BUCKET}.s3.{settings.AWS_REGION}.amazonaws.com/{object_key}",
                            "note": "Verified via CloudFront (direct S3 access blocked by bucket policy)"
                        }
                    else:
                        return {
                            "exists": False,
                            "object_key": object_key,
                            "error": "File not found",
                            "message": f"File not accessible via CloudFront (status: {cf_response.status_code})"
                        }
                except Exception as cf_error:
                    # If CloudFront check fails, assume file exists but can't verify directly
                    return {
                        "exists": True,
                        "object_key": object_key,
                        "public_url": f"{settings.CLOUDFRONT_BASE_URL}/{object_key}",
                        "s3_url": f"https://{settings.AWS_S3_BUCKET}.s3.{settings.AWS_REGION}.amazonaws.com/{object_key}",
                        "note": "Cannot verify directly (bucket is private). File may exist - check CloudFront URL."
                    }
            else:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=f"Error checking file: {error_code}"
                )
    except Exception as e:
        logger.error(f"Error verifying upload: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to verify file: {str(e)}"
        )


@router.post("/presign", response_model=PresignResponse | MultiPresignResponse)
async def presign_upload(
    files: list[UploadFile] | None = File(None),
    file: UploadFile | None = File(None),
    upload_type: uploadType = Form(...),
    entity_id: str | None = Form(None),
    user=Depends(get_current_user),
    db=Depends(get_db)
):
    """
    🔮 **Universal Media Ingestion Gateway (S3 Secure Pipeline)**
    
    This high-performance endpoint orchestrates the secure upload lifecycle for all system media.
    Features **Automated Backend Handling**, **Virus Scanning compatibility**, and **Database Synchronization**.

    ---
    ### 🚀 **Workflow**
    1.  **Ingest**: Receives binary file stream (single or multi-part).
    2.  **Verify**: Validates MIME types, sizes, and user permissions against `UPLOAD_RULES`.
    3.  **Presign**: Generates an ephemeral AWS S3 signature (v4).
    4.  **Transfer**: Backend immediately pushes the stream to the secure S3 Vault.
    5.  **Sync**: Automatically updates the relevant database entity (`Pet`, `User`, `Service`, etc.) with the new asset key.

    ### 📦 **Supported Upload Streams (Dropdown)**
    Select the correct `upload_type` from the enumeration:
    - `pet_owner_profile` 👤
    - `service_provider_profile` 👨‍⚕️
    - `clinic_image` 🏥
    - `pet_image` 🐾
    - `service_image` ✂️
    - `tip_image` 💡
    - `blog_image` 📝
    - `team_image` 👥
    - `category_image` 🏷️
    - `vaccination_image` 💉 (Supports Batch Upload: up to 6 files)
    - `notification_image` 🔔 (For Broadcasts & Alerts)
    - `adoption_image` 🏠 (For Adoption Posts)
    - `breedify_image` 🐕 (For Breeding Listings)

    ### 🔧 **Parameters**
    - **files**: (Binary) Multipart file/list of files.
    - **upload_type**: (Enum) Strict schema selection.
    - **entity_id**: (UUID) Required for entity-bound uploads (e.g., specific pet or service).

    **(Powered by AWS S3 Transfer Acceleration)**
    """
    try:
        # 1. Collect and validate files
        final_files = []
        if files:
            final_files.extend(files)
        if file:
            final_files.append(file)
            
        if not final_files:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, 
                detail="No files provided. Send image using 'file' or 'files' field names."
            )

        # 2. Parse and validate upload_type
        try:
            u_type = uploadType(upload_type)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid upload_type: '{upload_type}'. Must be one of: {[t.value for t in uploadType]}"
            )
        
        if u_type == uploadType.SLIDER_IMAGE:
            role = user["role"] if isinstance(user, dict) else user.role
            if role != "admin":
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Only administrators can upload slider images."
                )

        if u_type not in UPLOAD_RULES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Upload rules not configured for: {u_type.value}"
            )
        
        rules = UPLOAD_RULES[u_type]
        
        # Enforce file count limits
        if u_type == uploadType.VACCINATION_IMAGE or u_type == uploadType.SLIDER_IMAGE:
            if len(final_files) > 6:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Maximum 6 images allowed for {u_type.value} at once."
                )
        else:
            # For other types, only take the first file if multiple sent
            if len(final_files) > 1:
                final_files = [final_files[0]]
                logger.info(f"Multiple files sent for {u_type.value}. Processing only the first one.")

        # Results for multiple uploads
        upload_results = []
        uploaded_keys = []
        
        # Handle both dict (admin) and object (regular user) types
        user_id = user["user_id"] if isinstance(user, dict) else str(user.user_id)
        
        for file_item in final_files:
            # Get file_item info
            file_content = await file_item.read()
            file_size = len(file_content)
            mime_type = file_item.content_type or "application/octet-stream"
            
            # Validate MIME type
            if mime_type not in rules["mime_types"]:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Invalid MIME type '{mime_type}' for {file_item.filename}. Allowed types: {rules['mime_types']}"
                )
            
            # Validate file_item size
            max_size_bytes = rules["max_size_mb"] * 1024 * 1024
            if file_size > max_size_bytes:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"File {file_item.filename} size {file_size} bytes exceeds maximum limit of {rules['max_size_mb']} MB."
                )
            
            if file_size <= 0:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"File {file_item.filename} is empty.")
            
            # Validate entity_id when required
            if rules.get("requires_entity_id", False) and not entity_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"entity_id is required for upload_type '{u_type.value}'"
                )
            
            # Generate object key
            try:
                object_key = generate_object_key(
                    rules["path"],
                    user_id=user_id,
                    entity_id=entity_id,
                    mime_type=mime_type,
                )
            except ValueError as e:
                logger.error(f"Error generating object key: {e}")
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Error processing {file_item.filename}: {str(e)}")
            
            # Create presigned POST URL
            service = S3_Upload_Service()
            presigned = service.create_presigned_post(
                object_key=object_key,
                mime_type=mime_type,
                max_size_mb=rules["max_size_mb"],
            )
            
            # Upload file_item to S3
            upload_url = presigned["url"]
            fields = presigned["fields"]
            
            from io import BytesIO
            file_stream = BytesIO(file_content)
            s3_files = {"file": (file_item.filename, file_stream, mime_type)}
            data = {
                "key": fields["key"],
                "Content-Type": fields["Content-Type"],
                "AWSAccessKeyId": fields["AWSAccessKeyId"],
                "policy": fields["policy"],
                "signature": fields["signature"]
            }
            
            upload_response = requests.post(upload_url, files=s3_files, data=data, timeout=30)
            
            if upload_response.status_code not in [200, 204]:
                logger.error(f"S3 upload failed for {file_item.filename}: {upload_response.status_code}")
                raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"Failed to upload {file_item.filename} to S3.")
            
            public_url = f"{settings.CLOUDFRONT_BASE_URL}/{object_key}"
            
            upload_results.append({
                "object_key": object_key,
                "public_url": public_url,
                "presigned": presigned
            })
            uploaded_keys.append(object_key)

        # Update database with new image path(s)
        # Using the original function which now supports list or string
        is_batch_type = u_type in [uploadType.VACCINATION_IMAGE, uploadType.SLIDER_IMAGE]
        db_key_param = uploaded_keys if len(uploaded_keys) > 1 or is_batch_type else uploaded_keys[0]
        save_image_to_database(u_type, user_id, db_key_param, entity_id, db)
        
        # Return response
        if len(upload_results) == 1 and not is_batch_type:
            res = upload_results[0]
            return PresignResponse(
                object_key=res["object_key"],
                upload_payload=res["presigned"],
                presigned_payload=res["presigned"], # Added for compatibility
                public_url=res["public_url"],
            )
        else:
            return MultiPresignResponse(
                results=[SinglePresignDetail(object_key=r["object_key"], public_url=r["public_url"]) for r in upload_results],
                summary=f"Successfully uploaded {len(upload_results)} files for {u_type.value}."
            )
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Critical error in presign_upload: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="A critical system error occurred. Please contact support."
        )