from datetime import datetime
from zoneinfo import ZoneInfo
import uuid
from sqlalchemy import Column, String, Text, DateTime, text
from sqlalchemy.dialects.postgresql import UUID
from app.config.database import Base

IST = ZoneInfo("Asia/Kolkata")
IST_NOW_SQL = text("TIMEZONE('Asia/Kolkata', NOW())")


def now_ist() -> datetime:
    return datetime.now(IST)


class ContactMessage(Base):
    __tablename__ = "contact_messages"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    name = Column(String(255), nullable=False)
    email = Column(String(255), nullable=False)
    subject = Column(String(255), nullable=False)
    message = Column(Text, nullable=False)
    status = Column(String(50), nullable=False, server_default="Pending", default="Pending")
    response = Column(Text, nullable=True)
    response_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=now_ist, server_default=IST_NOW_SQL, nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        default=now_ist,
        onupdate=now_ist,
        server_default=IST_NOW_SQL,
        server_onupdate=IST_NOW_SQL,
        nullable=False,
    )
