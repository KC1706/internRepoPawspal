"""
Timezone utility module for handling Indian Standard Time (IST) across the application.
All datetime operations should use IST timezone from this module.
"""
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo

# Indian Standard Time timezone
IST = ZoneInfo("Asia/Kolkata")

def now_ist() -> datetime:
    """Get current datetime in IST timezone."""
    return datetime.now(IST)

def utc_to_ist(dt: datetime) -> datetime:
    """Convert UTC datetime to IST."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(IST)

def ist_to_utc(dt: datetime) -> datetime:
    """Convert IST datetime to UTC."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=IST)
    return dt.astimezone(timezone.utc)
