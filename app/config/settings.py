from pydantic_settings import BaseSettings
import os

class Settings(BaseSettings):
    DATABASE_URL: str
    SECRET_KEY: str
    ACCESS_TOKEN_EXPIRE_MINUTES: int
    REFRESH_TOKEN_EXPIRE_DAYS: int
    ADMIN_EMAIL: str
    ADMIN_PASSWORD: str
    DB_ECHO: bool = False  # Set to True for development SQL logging
    # all secrets has to added here after defining in .env file
    
    #s3 env loading
    AWS_ACCESS_KEY_ID:str
    AWS_SECRET_ACCESS_KEY:str
    AWS_REGION:str
    AWS_S3_BUCKET:str
    CLOUDFRONT_BASE_URL:str
    UPLOAD_PREFIX:str
    PRESIGN_EXPIRY_SECONDS:int
    MAX_UPLOAD_SIZE_MB:int
    
    #firebase
    FIREBASE_SERVICE_ACCOUNT:str
    ADMIN_EMAILS: str

    @property
    def admin_email_list(self):
        return [e.strip().lower() for e in self.ADMIN_EMAILS.split(",")]
    

    class Config:
        # Look for .env file at project root - supports both local and Render deployment
        # On Render, environment variables are set directly, so .env file is optional
        env_file = os.path.join(os.path.dirname(__file__), "..", "..", ".env")
        env_file_encoding = 'utf-8'
        # Allow .env file to be missing (Render sets env vars directly)
        extra = 'ignore'

settings = Settings()