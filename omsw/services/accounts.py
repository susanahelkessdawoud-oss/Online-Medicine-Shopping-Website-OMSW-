"""AccountService — registration, verification, authentication (SRS FR-001..FR-013)."""
from ..db import get_db, transaction
from ..repositories.users import UserRepository
from ..security import hash_password, verify_password


class InvalidCredentials(Exception):
    """Wrong e-mail or password. The message never says which one (NFR-014)."""


class AccountUnavailable(Exception):
    """Account exists and password is right, but it is not verified, is deactivated, or is locked."""


class AccountService:
    def __init__(self):
        self.db = get_db()
        self.users = UserRepository(self.db)

    def create_user(self, full_name, email, phone, password, role="CUSTOMER", active=False) -> int:
        with transaction():
            uid = self.users.insert(full_name.strip(), email, phone, hash_password(password), role, active)
            if role == "CUSTOMER":
                self.db.execute("INSERT INTO carts (user_id) VALUES (?)", (uid,))
        return uid

    def authenticate(self, email, password):
        user = self.users.by_email(email or "")
        if user is None or not verify_password(user["password_hash"], password or ""):
            raise InvalidCredentials()
        if not user["is_active"]:
            raise AccountUnavailable("This account is not active. Check your e-mail for the verification link.")
        return user
