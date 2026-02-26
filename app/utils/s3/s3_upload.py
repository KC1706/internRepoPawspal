import logging
from botocore.exceptions import ClientError, BotoCoreError
from app.utils.s3.s3_client import get_s3_client
from app.config.settings import settings

logger = logging.getLogger(__name__)

class S3_Upload_Service:
    def __init__(self):
        try:
            self.client = get_s3_client()
        except Exception as e:
            logger.error(f"Failed to initialize S3 client: {e}", exc_info=True)
            raise ValueError(f"Failed to initialize S3 client: {str(e)}")
    
    def create_presigned_post(
        self,
        *,
        object_key: str,
        mime_type: str,
        max_size_mb: int
    ):
        """
        Generate a presigned POST URL for uploading files to S3.
        
        Args:
            object_key: S3 object key (path) where the file will be stored
            mime_type: MIME type of the file
            max_size_mb: Maximum file size in MB
            
        Returns:
            Dictionary containing presigned POST URL and fields
            
        Raises:
            ValueError: If S3 client is not initialized
            ClientError: If AWS S3 operation fails
        """
        if not self.client:
            raise ValueError("S3 client is not initialized")
        
        try:
            return self.client.generate_presigned_post(
                Bucket=settings.AWS_S3_BUCKET,
                Key=object_key,
                Fields={"Content-Type": mime_type},
                Conditions=[
                    {"Content-Type": mime_type},
                    ["content-length-range", 1, max_size_mb * 1024 * 1024],
                ],
                ExpiresIn=settings.PRESIGN_EXPIRY_SECONDS,
            )
        except ClientError as e:
            error_code = e.response.get("Error", {}).get("Code", "Unknown")
            logger.error(f"AWS S3 ClientError: {error_code} - {e}", exc_info=True)
            raise ValueError(f"AWS S3 error ({error_code}): {str(e)}")
        except BotoCoreError as e:
            logger.error(f"AWS BotoCoreError: {e}", exc_info=True)
            raise ValueError(f"AWS configuration error: {str(e)}")
        except Exception as e:
            logger.error(f"Unexpected error generating presigned POST: {e}", exc_info=True)
            raise ValueError(f"Failed to generate presigned URL: {str(e)}")

    def create_presigned_get(self, object_key: str, expiration: int = 3600) -> str:
        """
        Generate a presigned GET URL for downloading/viewing files from S3.
        
        Args:
            object_key: S3 object key
            expiration: Expiration time in seconds (default 1 hour)
            
        Returns:
            Presigned URL string
        """
        if not self.client:
            raise ValueError("S3 client is not initialized")
            
        try:
            url = self.client.generate_presigned_url(
                ClientMethod="get_object",
                Params={
                    "Bucket": settings.AWS_S3_BUCKET,
                    "Key": object_key
                },
                ExpiresIn=expiration
            )
            return url
        except ClientError as e:
            logger.error(f"AWS S3 ClientError in presigned GET: {e}", exc_info=True)
            return None
        except Exception as e:
            logger.error(f"Unexpected error in presigned GET: {e}", exc_info=True)
            return None
