"""Single source of 'now' so time-based rules (lock-out, token expiry, idle timeout) are testable."""
from datetime import date, datetime, timezone
import logging
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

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
    utc_now = now().replace(tzinfo=timezone.utc)
    if not has_app_context():
        return utc_now.date()
    key = current_app.config.get("STORE_TIMEZONE", "Africa/Cairo")
    try:
        return utc_now.astimezone(ZoneInfo(key)).date()
    except ZoneInfoNotFoundError:
        # Windows has no IANA time-zone database; requirements.txt installs tzdata for it. If it is still missing,
        # use the computer's own time zone (normally the pharmacy's) instead of failing every page.
        logging.getLogger(__name__).warning("Time zone %s not found (pip install tzdata); using the computer's clock.", key)
        return utc_now.astimezone().date()


def iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def parse(value) -> datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value
    return datetime.strptime(str(value)[:19], "%Y-%m-%d %H:%M:%S")
