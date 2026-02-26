import logging
import boto3
from botocore.exceptions import ClientError, BotoCoreError
from app.config.settings import settings

logger = logging.getLogger(__name__)

_s3_client = None

def get_s3_client():
    """
    Get or create a singleton S3 client instance.
    
    Returns:
        boto3.client: S3 client instance
        
    Raises:
        ValueError: If AWS credentials are missing or invalid
    """
    global _s3_client
    
    if _s3_client is None:
        # Validate AWS settings
        if not settings.AWS_ACCESS_KEY_ID or not settings.AWS_SECRET_ACCESS_KEY:
            raise ValueError("AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY must be set")
        
        if not settings.AWS_REGION:
            raise ValueError("AWS_REGION must be set")
        
        if not settings.AWS_S3_BUCKET:
            raise ValueError("AWS_S3_BUCKET must be set")
        
        # Check for placeholder values
        placeholder_values = [
            "your-aws-access-key-id",
            "your-aws-secret-access-key",
            "your-s3-bucket-name",
            "your-cloudfront-url.cloudfront.net"
        ]
        
        if settings.AWS_ACCESS_KEY_ID.lower() in placeholder_values:
            raise ValueError(
                "AWS_ACCESS_KEY_ID is set to a placeholder value. "
                "Please update your .env file with real AWS credentials. "
                "See AWS setup documentation for details."
            )
        
        if settings.AWS_SECRET_ACCESS_KEY.lower() in placeholder_values:
            raise ValueError(
                "AWS_SECRET_ACCESS_KEY is set to a placeholder value. "
                "Please update your .env file with real AWS credentials."
            )
        
        if settings.AWS_S3_BUCKET.lower() in placeholder_values:
            raise ValueError(
                "AWS_S3_BUCKET is set to a placeholder value. "
                "Please update your .env file with your actual S3 bucket name."
            )
        
        if "your-cloudfront-url" in settings.CLOUDFRONT_BASE_URL.lower():
            logger.warning(
                "CLOUDFRONT_BASE_URL appears to be a placeholder. "
                "Update it with your actual CloudFront distribution URL."
            )
        
        try:
            _s3_client = boto3.client(
                "s3",
                aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
                aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
                region_name=settings.AWS_REGION
            )
            logger.info(f"S3 client initialized for region: {settings.AWS_REGION}, bucket: {settings.AWS_S3_BUCKET}")
        except Exception as e:
            logger.error(f"Failed to create S3 client: {e}", exc_info=True)
            raise ValueError(f"Failed to initialize S3 client: {str(e)}")
    
    return _s3_client