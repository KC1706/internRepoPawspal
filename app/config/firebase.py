import firebase_admin
from firebase_admin import credentials, auth
from app.config.settings import settings
import logging
import json
from fastapi import HTTPException, status

logger = logging.getLogger(__name__)

def initialize_firebase():
    if not firebase_admin._apps:
        try:
            # Parse JSON string from environment variable
            if isinstance(settings.FIREBASE_SERVICE_ACCOUNT, str):
                service_account = json.loads(settings.FIREBASE_SERVICE_ACCOUNT)
            else:
                service_account = settings.FIREBASE_SERVICE_ACCOUNT
            
            cred = credentials.Certificate(service_account)
            firebase_admin.initialize_app(cred)
            logger.info("Firebase initialized successfully")
        except Exception as e:
            logger.error(f"Firebase initialization failed: {str(e)}")
            # raise  <-- Commented out to allow app startup without Firebase in dev


# verify firebase token
def verify_firebase_token(id_token: str) -> dict:
    try:
        logger.info(f"Verifying Firebase token (length: {len(id_token)})")
        decoded_token = auth.verify_id_token(
            id_token,
            check_revoked=True
        )
        logger.info(f"Firebase token verified successfully for uid: {decoded_token.get('uid')}")
        return decoded_token
    except auth.RevokedIdTokenError:
        logger.warning("Firebase token revoked")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Firebase token has been revoked")
    except auth.ExpiredIdTokenError:
        logger.warning("Firebase token expired")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Firebase token has been expired")
    except auth.InvalidIdTokenError:
        logger.warning("Invalid Firebase token")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid Firebase token")
    except Exception as e:
        logger.error(f"Firebase token verification failed: {str(e)}", exc_info=True)
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"Firebase token verification failed: {str(e)}")