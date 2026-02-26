import uuid

# MIME type to file extension mapping
MIME_TO_EXTENSION = {
    "image/jpeg": "jpg",
    "image/jpg": "jpg",
    "image/png": "png",
    "image/gif": "gif",
    "image/webp": "webp",
    "image/pdf": "pdf",
    "application/pdf": "pdf",
}

def generate_object_key(
    
    path_template:str,
    *,
    user_id:str,
    entity_id:str|None,
    mime_type:str
) -> str:
    # Get extension from MIME type mapping, fallback to splitting
    extension = MIME_TO_EXTENSION.get(mime_type.lower())
    if not extension:
        # Fallback: try to extract from MIME type
        parts = mime_type.split("/")
        if len(parts) == 2:
            extension = parts[1].split("+")[0]  # Handle things like "image/svg+xml"
        else:
            extension = "bin"  # Default binary extension
    
    filename = f"{uuid.uuid4()}.{extension}"
    
    # Format path template with provided values
    # Only include entity_id if it's provided (for optional cases)
    format_kwargs = {"user_id": user_id}
    if entity_id is not None:
        format_kwargs["entity_id"] = entity_id
    
    try:
        base_path = path_template.format(**format_kwargs)
    except KeyError as e:
        raise ValueError(f"Missing required parameter for path template: {e}")
    
    return f"{base_path}/{filename}"