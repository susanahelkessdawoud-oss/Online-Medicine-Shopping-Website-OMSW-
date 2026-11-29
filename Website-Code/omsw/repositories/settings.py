"""Business values read from the settings table, not from code (FR-082, NFR-030)."""
from decimal import Decimal

from ..db import get_db


class SettingsRepository:
    def __init__(self, db=None):
        self.db = db or get_db()

    def get(self, key: str) -> str:
        row = self.db.execute("SELECT setting_value FROM settings WHERE setting_key = ?", (key,)).fetchone()
        if row is None:
            raise KeyError(f"Missing setting {key!r}; run 'flask --app omsw init-db'.")
        return row[0]

    def get_int(self, key: str) -> int:
        return int(self.get(key))

    def get_decimal(self, key: str) -> Decimal:
        return Decimal(self.get(key))

    def all(self):
        return self.db.execute("SELECT * FROM settings ORDER BY setting_key").fetchall()

    def set(self, key: str, value: str):
        self.db.execute("UPDATE settings SET setting_value = ?, updated_at = CURRENT_TIMESTAMP WHERE setting_key = ?",
                        (value, key))
