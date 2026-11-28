import os


class Config:
    SECRET_KEY = os.environ.get("OMSW_SECRET_KEY", "dev-only-change-me")
    DATABASE = os.environ.get("OMSW_DATABASE", os.path.join(os.getcwd(), "instance", "omsw.sqlite3"))
    UPLOAD_FOLDER = os.environ.get("OMSW_UPLOAD_FOLDER", os.path.join(os.getcwd(), "instance", "prescriptions"))
    PRODUCT_IMAGE_FOLDER = os.environ.get("OMSW_IMAGE_FOLDER", os.path.join(os.getcwd(), "instance", "product_images"))
    # Fernet key for prescription files at rest (NFR-016). Derived from SECRET_KEY when not set.
    FILE_ENCRYPTION_KEY = os.environ.get("OMSW_FILE_KEY")
    MAX_CONTENT_LENGTH = 6 * 1024 * 1024
    PRESCRIPTION_MAX_BYTES = 5 * 1024 * 1024            # TBD-03
    PRESCRIPTION_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "application/pdf": ".pdf"}
    STORE_TIMEZONE = os.environ.get("OMSW_TIMEZONE", "Africa/Cairo")
    SESSION_IDLE_MINUTES = 30                            # FR-013
    LOCKOUT_ATTEMPTS = 5                                 # FR-011
    LOCKOUT_MINUTES = 15                                 # FR-011
    RESET_TOKEN_MINUTES = 30                             # FR-012
    VERIFY_TOKEN_HOURS = 24                              # TBD-02
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("OMSW_SECURE_COOKIES", "0") == "1"
    BASE_URL = os.environ.get("OMSW_BASE_URL", "http://localhost:5000")
    # Notifications: "outbox" (development: messages kept in memory and logged) or "smtp".
    NOTIFIER = os.environ.get("OMSW_NOTIFIER", "outbox")
    OUTBOX_FOLDER = os.environ.get("OMSW_OUTBOX", os.path.join(os.getcwd(), "instance", "outbox"))
    SMTP_HOST = os.environ.get("OMSW_SMTP_HOST", "")
    SMTP_PORT = int(os.environ.get("OMSW_SMTP_PORT", "587"))
    SMTP_USER = os.environ.get("OMSW_SMTP_USER", "")
    SMTP_PASSWORD = os.environ.get("OMSW_SMTP_PASSWORD", "")
    MAIL_FROM = os.environ.get("OMSW_MAIL_FROM", "no-reply@omsw.local")
    ADMIN_EMAIL = os.environ.get("OMSW_ADMIN_EMAIL", "pharmacist@omsw.local")
    TESTING = False


class TestConfig(Config):
    TESTING = True
    OUTBOX_FOLDER = None
    SECRET_KEY = "test-secret"
    NOTIFIER = "outbox"
