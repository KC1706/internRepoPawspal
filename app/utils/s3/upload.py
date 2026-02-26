import logging
import uuid
from fastapi import UploadFile
from botocore.exceptions import ClientError
from app.utils.s3.s3_client import get_s3_client
from app.config.settings import settings

logger = logging.getLogger(__name__)

def upload_file_to_s3(file: UploadFile, subdirectory: str) -> str:
    """
    Uploads a file to S3 and returns the public CloudFront URL.
    
    Args:
        file: The FastAPI UploadFile object.
        subdirectory: The subdirectory in the bucket to store the file (e.g., "service_providers").
        
    Returns:
        str: The full CloudFront URL of the uploaded file.
        
    Raises:
        ValueError: If upload fails.
    """
    s3_client = get_s3_client()
    
    # Generate unique filename
    file_extension = file.filename.split(".")[-1] if "." in file.filename else ""
    unique_filename = f"{uuid.uuid4()}.{file_extension}"
    object_key = f"{subdirectory}/{unique_filename}"
    
    try:
        # Upload file
        # We need to seek to 0 in case the file was read previously
        file.file.seek(0)
        s3_client.upload_fileobj(
            file.file,
            settings.AWS_S3_BUCKET,
            object_key,
            ExtraArgs={
                "ContentType": file.content_type or "application/octet-stream"
            }
        )
        
        # Construct public URL
        # Ensure CLOUDFRONT_BASE_URL doesn't have a trailing slash and object_key doesn't have a leading one (it usually doesn't)
        base_url = settings.CLOUDFRONT_BASE_URL.rstrip("/")
        public_url = f"{base_url}/{object_key}"
        
        return public_url
        
    except ClientError as e:
        logger.error(f"Failed to upload file to S3: {e}", exc_info=True)
        raise ValueError(f"Failed to upload file: {str(e)}")
    except Exception as e:
        logger.error(f"Unexpected error uploading file to S3: {e}", exc_info=True)
        raise ValueError(f"Failed to upload file: {str(e)}")

def upload_bytes_to_s3(file_bytes: bytes, filename: str, content_type: str, subdirectory: str) -> str:
    """
    Uploads raw bytes to S3 and returns the public CloudFront URL.
    """
    s3_client = get_s3_client()
    
    file_extension = filename.split(".")[-1] if "." in filename else ""
    unique_filename = f"{uuid.uuid4()}.{file_extension}"
    object_key = f"{subdirectory}/{unique_filename}"
    
    try:
        from io import BytesIO
        file_stream = BytesIO(file_bytes)
        
        s3_client.upload_fileobj(
            file_stream,
            settings.AWS_S3_BUCKET,
            object_key,
            ExtraArgs={
                "ContentType": content_type
            }
        )
        
        base_url = settings.CLOUDFRONT_BASE_URL.rstrip("/")
        public_url = f"{base_url}/{object_key}"
        
        return public_url
        
    except ClientError as e:
        logger.error(f"Failed to upload bytes to S3: {e}", exc_info=True)
        raise ValueError(f"Failed to upload bytes: {str(e)}")
    except Exception as e:
        logger.error(f"Unexpected error uploading bytes to S3: {e}", exc_info=True)
        raise ValueError(f"Failed to upload bytes: {str(e)}")
