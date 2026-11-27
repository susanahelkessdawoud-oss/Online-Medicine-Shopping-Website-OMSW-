"""UserRepository — all SQL for users, auth_tokens and addresses. Parameterised queries only (NFR-014)."""
from ..db import get_db


class UserRepository:
    def __init__(self, db=None):
        self.db = db or get_db()

    # users
    def by_id(self, user_id):
        return self.db.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()

    def by_email(self, email):
        return self.db.execute("SELECT * FROM users WHERE email = ? COLLATE NOCASE", (email.strip(),)).fetchone()

    def insert(self, full_name, email, phone, password_hash, role, active):
        cur = self.db.execute(
            "INSERT INTO users (full_name, email, phone, password_hash, role, is_active) VALUES (?, ?, ?, ?, ?, ?)",
            (full_name, email.strip().lower(), phone, password_hash, role, 1 if active else 0))
        return cur.lastrowid

    UPDATABLE = {"full_name", "email", "phone", "password_hash", "is_active", "failed_login_count", "locked_until"}

    def update(self, user_id, **fields):
        assert set(fields) <= self.UPDATABLE, set(fields) - self.UPDATABLE
        cols = ", ".join(f"{k} = ?" for k in fields)
        self.db.execute(f"UPDATE users SET {cols} WHERE user_id = ?", (*fields.values(), user_id))

    # tokens
    def add_token(self, user_id, token_hash, token_type, expires_at):
        self.db.execute("INSERT INTO auth_tokens (user_id, token_hash, token_type, expires_at) VALUES (?, ?, ?, ?)",
                        (user_id, token_hash, token_type, expires_at))

    def find_token(self, token_hash, token_type):
        return self.db.execute("SELECT * FROM auth_tokens WHERE token_hash = ? AND token_type = ?",
                               (token_hash, token_type)).fetchone()

    def use_token(self, token_id, used_at):
        self.db.execute("UPDATE auth_tokens SET used_at = ? WHERE token_id = ?", (used_at, token_id))

    def expire_tokens(self, user_id, token_type, now):
        """Supersede earlier unused links: they expire now (used_at stays NULL, so 'used' keeps meaning 'used')."""
        self.db.execute("UPDATE auth_tokens SET expires_at = ? WHERE user_id = ? AND token_type = ? AND used_at IS NULL"
                        " AND expires_at > ?", (now, user_id, token_type, now))

    # addresses
    def addresses(self, user_id):
        return self.db.execute("SELECT * FROM addresses WHERE user_id = ? ORDER BY is_default DESC, address_id",
                               (user_id,)).fetchall()

    def address(self, user_id, address_id):
        return self.db.execute("SELECT * FROM addresses WHERE user_id = ? AND address_id = ?",
                               (user_id, address_id)).fetchone()
