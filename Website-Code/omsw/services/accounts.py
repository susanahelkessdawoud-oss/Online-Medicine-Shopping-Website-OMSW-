"""AccountService — registration, verification, authentication, lock-out, reset, profile, addresses, removal.
SRS v2.0 FR-001..FR-014, FR-075..FR-077, NFR-009, NFR-010, NFR-015, NFR-019.
"""
from datetime import timedelta

from flask import current_app

from .. import clock
from ..db import get_db, transaction
from ..repositories.users import UserRepository
from ..security import hash_password, hash_token, new_token, password_problems, verify_password
from . import notifications, validation
from .validation import ValidationError

OPEN_STATUSES = ("PENDING", "AWAITING_RX", "CONFIRMED", "SHIPPED")


class InvalidCredentials(Exception):
    """Wrong e-mail or password. The message never says which one."""


class AccountUnavailable(Exception):
    """Credentials may be right, but the account is unverified, deactivated or locked."""


class TokenError(Exception):
    pass


def _check_new_password(errors, password, confirm, field="password"):
    problems = password_problems(password or "")
    if problems:
        errors[field] = " ".join(problems)
    elif password != confirm:
        errors["confirm_password"] = "Passwords do not match."


class AccountService:
    def __init__(self):
        self.db = get_db()
        self.users = UserRepository(self.db)
        self.cfg = current_app.config

    # ---- creation ------------------------------------------------------------------------------
    def create_user(self, full_name, email, phone, password, role="CUSTOMER", active=False) -> int:
        with transaction():
            uid = self.users.insert(full_name.strip(), email, phone, hash_password(password), role, active)
            if role == "CUSTOMER":
                self.db.execute("INSERT INTO carts (user_id) VALUES (?)", (uid,))
        return uid

    def register(self, full_name, email, phone, password, confirm_password) -> int:
        errors = {}
        full_name = validation.require(errors, "full_name", full_name, "Enter your full name.", max_len=100)
        email = validation.email(errors, email)
        phone = validation.phone(errors, phone)
        _check_new_password(errors, password, confirm_password)
        if "email" not in errors and self.users.by_email(email):
            errors["email"] = "This e-mail address is already registered. Log in or reset your password."
        if errors:
            raise ValidationError(errors)
        uid = self.create_user(full_name, email, phone, password, active=False)
        self._send_verification(uid, email, full_name)
        return uid

    # ---- verification (FR-004, FR-075, NFR-015) ------------------------------------------------
    def _send_verification(self, uid, email, name):
        raw = new_token()
        expires = clock.now() + timedelta(hours=self.cfg["VERIFY_TOKEN_HOURS"])
        with transaction():
            self.users.expire_tokens(uid, "EMAIL_VERIFICATION", clock.iso(clock.now()))
            self.users.add_token(uid, hash_token(raw), "EMAIL_VERIFICATION", clock.iso(expires))
        notifications.send("verify", email, "Verify your OMSW account", name=name, token=raw,
                           hours=self.cfg["VERIFY_TOKEN_HOURS"])

    def _valid_token(self, raw, token_type):
        tok = self.users.find_token(hash_token(raw or ""), token_type)
        if tok is None or tok["used_at"] is not None:
            raise TokenError("This link is not valid or has already been used.")
        if clock.parse(tok["expires_at"]) <= clock.now():
            raise TokenError("This link has expired.")
        return tok

    def verify_email(self, raw):
        tok = self._valid_token(raw, "EMAIL_VERIFICATION")
        with transaction():
            self.users.use_token(tok["token_id"], clock.iso(clock.now()))
            self.users.update(tok["user_id"], is_active=1)

    def is_unverified(self, user) -> bool:
        """Inactive and never verified (as opposed to deactivated by the admin or removed)."""
        if user["is_active"]:
            return False
        row = self.db.execute(
            "SELECT COUNT(*) AS issued, COUNT(used_at) AS used FROM auth_tokens"
            " WHERE user_id = ? AND token_type = 'EMAIL_VERIFICATION'", (user["user_id"],)).fetchone()
        return row["issued"] > 0 and row["used"] == 0

    def resend_verification(self, email):
        user = self.users.by_email(email or "")
        if user is not None and self.is_unverified(user):
            self._send_verification(user["user_id"], user["email"], user["full_name"])

    # ---- authentication and lock-out (FR-007, FR-008, FR-011, FR-077) ---------------------------
    def authenticate(self, email, password):
        user = self.users.by_email(email or "")
        if user is None:
            raise InvalidCredentials()
        now = clock.now()
        locked_until = clock.parse(user["locked_until"])
        if locked_until and locked_until > now:
            raise AccountUnavailable(
                f"This account is locked after too many failed log-in attempts. Try again after "
                f"{locked_until.strftime('%H:%M')} UTC, or reset your password.")
        if not verify_password(user["password_hash"], password or ""):
            self._record_failure(user, now)
            raise InvalidCredentials()
        if not user["is_active"]:
            if self.is_unverified(user):
                raise AccountUnavailable("This account is not active yet. Open the verification link we e-mailed "
                                         "you, or request a new one.")
            raise AccountUnavailable("This account is not active. It has been deactivated; contact the pharmacy.")
        with transaction():
            self.users.update(user["user_id"], failed_login_count=0, locked_until=None)
        return self.users.by_id(user["user_id"])

    def _record_failure(self, user, now):
        """Count the failure atomically: parallel wrong guesses each add one (code review PR #1)."""
        with transaction():
            count = self.db.execute("UPDATE users SET failed_login_count = failed_login_count + 1 WHERE user_id = ?"
                                    " RETURNING failed_login_count", (user["user_id"],)).fetchone()[0]
            if count < self.cfg["LOCKOUT_ATTEMPTS"]:
                return
            until = now + timedelta(minutes=self.cfg["LOCKOUT_MINUTES"])
            self.users.update(user["user_id"], failed_login_count=0, locked_until=clock.iso(until))
            notifications.send_after_commit("locked", user["email"], "Your OMSW account was locked",
                                            name=user["full_name"], minutes=self.cfg["LOCKOUT_MINUTES"],
                                            attempts=self.cfg["LOCKOUT_ATTEMPTS"])

    # ---- password reset (FR-012, FR-076) -------------------------------------------------------
    def request_password_reset(self, email):
        user = self.users.by_email(email or "")
        if user is None or user["email"].endswith("@removed.invalid"):
            return                                       # same response either way: no account enumeration
        raw = new_token()
        now = clock.now()
        with transaction():
            self.users.expire_tokens(user["user_id"], "PASSWORD_RESET", clock.iso(now))
            self.users.add_token(user["user_id"], hash_token(raw), "PASSWORD_RESET",
                                 clock.iso(now + timedelta(minutes=self.cfg["RESET_TOKEN_MINUTES"])))
        notifications.send("reset", user["email"], "Reset your OMSW password", name=user["full_name"], token=raw,
                           minutes=self.cfg["RESET_TOKEN_MINUTES"])

    def check_reset_token(self, raw):
        return self._valid_token(raw, "PASSWORD_RESET")

    def reset_password(self, raw, password, confirm_password):
        tok = self.check_reset_token(raw)
        errors = {}
        _check_new_password(errors, password, confirm_password)
        if errors:
            raise ValidationError(errors)
        with transaction():
            self.users.use_token(tok["token_id"], clock.iso(clock.now()))
            self.users.update(tok["user_id"], password_hash=hash_password(password), failed_login_count=0,
                              locked_until=None)

    # ---- profile (FR-005) ----------------------------------------------------------------------
    def update_profile(self, uid, full_name, phone):
        errors = {}
        full_name = validation.require(errors, "full_name", full_name, "Enter your full name.", max_len=100)
        phone = validation.phone(errors, phone)
        if errors:
            raise ValidationError(errors)
        with transaction():
            self.users.update(uid, full_name=full_name, phone=phone)

    def change_password(self, uid, current, password, confirm_password):
        errors = {}
        user = self.users.by_id(uid)
        if not verify_password(user["password_hash"], current or ""):
            errors["current_password"] = "The current password is incorrect."
        _check_new_password(errors, password, confirm_password)
        if errors:
            raise ValidationError(errors)
        with transaction():
            self.users.update(uid, password_hash=hash_password(password))

    # ---- addresses (FR-006) --------------------------------------------------------------------
    @staticmethod
    def _address_fields(street, city, phone):
        errors = {}
        street = validation.require(errors, "street", street, "Enter the street and building.", max_len=150)
        city = validation.require(errors, "city", city, "Enter the city.", max_len=60)
        phone = validation.phone(errors, phone, required=False)
        if errors:
            raise ValidationError(errors)
        return street, city, phone

    def add_address(self, uid, street, city, phone) -> int:
        street, city, phone = self._address_fields(street, city, phone)
        with transaction():
            has_default = self.db.execute("SELECT 1 FROM addresses WHERE user_id = ? AND is_default = 1",
                                          (uid,)).fetchone()
            cur = self.db.execute("INSERT INTO addresses (user_id, street, city, phone, is_default) VALUES (?, ?, ?, ?, ?)",
                                  (uid, street, city, phone, 0 if has_default else 1))
        return cur.lastrowid

    def get_address(self, uid, address_id):
        return self.users.address(uid, address_id)           # None when it belongs to someone else (NFR-013)

    def update_address(self, uid, address_id, street, city, phone):
        street, city, phone = self._address_fields(street, city, phone)
        with transaction():
            self.db.execute("UPDATE addresses SET street = ?, city = ?, phone = ? WHERE user_id = ? AND address_id = ?",
                            (street, city, phone, uid, address_id))

    def set_default_address(self, uid, address_id):
        with transaction():
            self.db.execute("UPDATE addresses SET is_default = CASE WHEN address_id = ? THEN 1 ELSE 0 END WHERE user_id = ?",
                            (address_id, uid))

    def delete_address(self, uid, address_id):
        with transaction():
            row = self.users.address(uid, address_id)
            self.db.execute("DELETE FROM addresses WHERE user_id = ? AND address_id = ?", (uid, address_id))
            if row and row["is_default"]:
                self.db.execute("UPDATE addresses SET is_default = 1 WHERE address_id = "
                                "(SELECT MIN(address_id) FROM addresses WHERE user_id = ?)", (uid,))

    # ---- removal request (NFR-019) -------------------------------------------------------------
    def remove_account(self, uid, password):
        user = self.users.by_id(uid)
        if not verify_password(user["password_hash"], password or ""):
            raise ValidationError({"remove_password": "The password is incorrect."})
        placeholders = ",".join("?" * len(OPEN_STATUSES))
        open_orders = self.db.execute(f"SELECT COUNT(*) FROM orders WHERE user_id = ? AND status IN ({placeholders})",
                                      (uid, *OPEN_STATUSES)).fetchone()[0]
        if open_orders:
            raise ValidationError({"remove_password": "You have open orders. Wait until they are delivered or "
                                                      "cancel them, then ask again."})
        with transaction():
            self.users.update(uid, full_name="Removed customer", email=f"removed-{uid}@removed.invalid", phone=None,
                              password_hash=hash_password(new_token()), is_active=0, failed_login_count=0,
                              locked_until=None)
            self.db.execute("DELETE FROM addresses WHERE user_id = ?", (uid,))
            self.db.execute("DELETE FROM cart_items WHERE cart_id IN (SELECT cart_id FROM carts WHERE user_id = ?)", (uid,))
            self.db.execute("DELETE FROM auth_tokens WHERE user_id = ?", (uid,))
