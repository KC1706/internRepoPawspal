import os
from fastapi import UploadFile
from datetime import datetime
import shutil

# -------------------- File Upload --------------------
# Create uploads directory relative to this file's location (ensures it works from anywhere)
UTILS_DIR = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(UTILS_DIR)
UPLOAD_DIR = os.path.join(APP_DIR, "uploads", "blog")

if not os.path.exists(UPLOAD_DIR):
    os.makedirs(UPLOAD_DIR)


def save_image(file: UploadFile) -> str:
    """Save uploaded image file and return the file path."""
    if not file:
        return None
    
    try:
        # Generate unique filename with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_")
        filename = f"{timestamp}{file.filename}"
        file_path = os.path.join(UPLOAD_DIR, filename)
        
        # Save the file
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        # Return relative path for database storage
        return f"uploads/blog/{filename}"
    except Exception as e:
        print(f"Error saving image: {e}")
        return None