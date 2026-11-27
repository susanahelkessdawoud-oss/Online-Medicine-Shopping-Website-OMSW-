"""Single source of 'now' so time-based rules (lock-out, token expiry, idle timeout) are testable."""
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from flask import current_app, has_app_context


def now() -> datetime:
    """Naive UTC datetime. Tests may set app.config['NOW'] to a callable returning a fixed time."""
    if has_app_context():
        hook = current_app.config.get("NOW")
        if hook:
            return hook()
    return datetime.now(timezone.utc).replace(tzinfo=None)


def today() -> date:
    """Calendar date at the pharmacy (config STORE_TIMEZONE). Expiry dates are compared with this (NFR-005)."""
    tz = ZoneInfo(current_app.config.get("STORE_TIMEZONE", "Africa/Cairo")) if has_app_context() else timezone.utc
    return now().replace(tzinfo=timezone.utc).astimezone(tz).date()


def iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def parse(value) -> datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value
    return datetime.strptime(str(value)[:19], "%Y-%m-%d %H:%M:%S")
