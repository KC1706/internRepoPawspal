"""
Utility functions for MIME type detection and validation.
"""
import os
import mimetypes
from typing import Optional

# Extension to MIME type mapping (more reliable than mimetypes)
EXTENSION_TO_MIME = {
    # Images
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".svg": "image/svg+xml",
    ".bmp": "image/bmp",
    ".ico": "image/x-icon",
    # Documents
    ".pdf": "application/pdf",
    ".doc": "application/msword",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xls": "application/vnd.ms-excel",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    # Text
    ".txt": "text/plain",
    ".csv": "text/csv",
    # Archives
    ".zip": "application/zip",
    ".rar": "application/x-rar-compressed",
}


def detect_mime_type_from_path(file_path: str) -> Optional[str]:
    """
    Detect MIME type from file path/extension.
    
    Args:
        file_path: File path or filename
        
    Returns:
        MIME type string or None if not detected
    """
    # Get file extension
    _, ext = os.path.splitext(file_path.lower())
    
    # First try our mapping
    if ext in EXTENSION_TO_MIME:
        return EXTENSION_TO_MIME[ext]
    
    # Fallback to mimetypes module
    mime_type, _ = mimetypes.guess_type(file_path)
    return mime_type


def normalize_mime_type(mime_type_input: str) -> tuple[str, Optional[str]]:
    """
    Normalize MIME type input. Handles both MIME types and file paths.
    
    Args:
        mime_type_input: Either a MIME type (e.g., "image/jpeg") or file path
        
    Returns:
        Tuple of (normalized_mime_type, original_input_if_path)
        If input was a path, returns the detected MIME type and the original path
        If input was already a MIME type, returns it and None
    """
    # Check if it looks like a file path (contains path separators or has extension)
    if "/" in mime_type_input and not mime_type_input.startswith("image/") and not mime_type_input.startswith("application/"):
        # Likely a file path
        detected_mime = detect_mime_type_from_path(mime_type_input)
        if detected_mime:
            return detected_mime, mime_type_input
        else:
            # Return as-is but it's probably invalid
            return mime_type_input, mime_type_input
    
    # Check if it's a valid MIME type format (contains a slash)
    if "/" in mime_type_input:
        # Already a MIME type
        return mime_type_input, None
    
    # Might be just an extension (e.g., "jpeg", ".jpeg")
    if mime_type_input.startswith("."):
        ext = mime_type_input.lower()
    else:
        ext = f".{mime_type_input.lower()}"
    
    if ext in EXTENSION_TO_MIME:
        return EXTENSION_TO_MIME[ext], None
    
    # Unknown format, return as-is
    return mime_type_input, None


def is_file_path(input_str: str) -> bool:
    """
    Check if input string looks like a file path.
    
    Args:
        input_str: String to check
        
    Returns:
        True if it looks like a file path
    """
    # Check for path separators (works on both Unix and Windows)
    if "/" in input_str or "\\" in input_str:
        # Check if it's not a MIME type (MIME types have format "type/subtype")
        if not (input_str.startswith("image/") or input_str.startswith("application/") or 
                input_str.startswith("text/") or input_str.startswith("video/") or
                input_str.startswith("audio/")):
            return True
    
    # Check if it has a file extension but no slash (just filename)
    if "." in input_str and "/" not in input_str and "\\" not in input_str:
        _, ext = os.path.splitext(input_str)
        if ext and len(ext) > 1:  # Has a valid extension
            return True
    
    return False

