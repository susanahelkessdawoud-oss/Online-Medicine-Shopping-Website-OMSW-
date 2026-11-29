"""Server-side input validation shared by all services (NFR-014, NFR-022)."""
import re

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
PHONE_RE = re.compile(r"^\+?[0-9][0-9 \-]{6,18}$")


class ValidationError(Exception):
    """Carries a field -> message map so each error can be shown next to its field."""

    def __init__(self, errors: dict):
        super().__init__("; ".join(f"{k}: {v}" for k, v in errors.items()))
        self.errors = errors


def require(errors, field, value, message, max_len=None):
    value = (value or "").strip()
    if not value:
        errors[field] = message
    elif max_len and len(value) > max_len:
        errors[field] = f"Use at most {max_len} characters."
    return value


def email(errors, value, field="email"):
    value = (value or "").strip().lower()
    if not EMAIL_RE.match(value) or len(value) > 120:
        errors[field] = "Enter a valid e-mail address."
    return value


def phone(errors, value, field="phone", required=True):
    value = (value or "").strip()
    if not value and not required:
        return None
    if not PHONE_RE.match(value):
        errors[field] = "Enter a valid phone number (digits only, 7 to 19 characters)."
    return value
