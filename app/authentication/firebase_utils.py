from fastapi import HTTPException
from app.config.settings import settings

def resolve_role(email: str, role: str) -> str:
    email = email.lower()

    if role == "admin":
        if email not in settings.admin_email_list:
            raise HTTPException(403, "Not allowed as admin")
        return "admin"

    if role in ["pet_owner", "service_provider", "lab_tech"]:
        return role

    raise HTTPException(400, "Invalid role")
