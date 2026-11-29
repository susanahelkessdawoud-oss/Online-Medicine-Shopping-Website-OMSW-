"""Admin management of customer accounts and business settings (UC-12; FR-015..FR-017, FR-082, NFR-030)."""
from decimal import Decimal, InvalidOperation

from ..db import get_db, transaction
from ..repositories.products import like_pattern
from ..repositories.settings import SettingsRepository
from . import audit
from .validation import ValidationError

LIST_SQL = """
SELECT u.user_id, u.full_name, u.email, u.phone, u.created_at, u.is_active, u.locked_until,
       (SELECT COUNT(*) FROM orders o WHERE o.user_id = u.user_id) AS order_count
FROM users u WHERE u.role = 'CUSTOMER'
"""

SETTINGS = {
    # key: (label, kind, minimum, maximum)
    "delivery_fee": ("Delivery fee (EGP)", "money", Decimal("0"), Decimal("100000")),
    "free_delivery_threshold": ("Free delivery from subtotal (EGP)", "money", Decimal("0"), Decimal("100000000")),
    "default_reorder_level": ("Default reorder level (units)", "int", 0, 100000),
    # BR-4: at most 10; the cart_items CHECK constraint enforces the same ceiling.
    "max_qty_per_product": ("Maximum units per product per order (1-10)", "int", 1, 10),
}


class UserAdminService:
    def __init__(self):
        self.db = get_db()

    def list(self, keyword=""):
        sql, params = LIST_SQL, []
        if keyword:
            pat = like_pattern(keyword.strip())
            sql += " AND (u.full_name LIKE ? ESCAPE '\\' OR u.email LIKE ? ESCAPE '\\' OR u.phone LIKE ? ESCAPE '\\')"
            params = [pat] * 3
        return self.db.execute(sql + " ORDER BY u.created_at DESC, u.user_id DESC", params).fetchall()

    def customer(self, user_id):
        return self.db.execute(LIST_SQL + " AND u.user_id = ?", (user_id,)).fetchone()

    def details(self, user_id):
        user = self.customer(user_id)
        if user is None:
            return None
        orders = self.db.execute("SELECT * FROM orders WHERE user_id = ? ORDER BY order_date DESC, order_id DESC",
                                 (user_id,)).fetchall()
        addresses = self.db.execute("SELECT * FROM addresses WHERE user_id = ? ORDER BY is_default DESC", (user_id,)).fetchall()
        return {"user": user, "orders": orders, "addresses": addresses}

    def set_active(self, user_id, active: bool, admin_id):
        """FR-017. Only customer accounts; deactivation also ends the customer's session on the next request."""
        user = self.customer(user_id)
        if user is None:
            raise LookupError(user_id)
        with transaction():
            self.db.execute("UPDATE users SET is_active = ?, failed_login_count = 0, locked_until = NULL"
                            " WHERE user_id = ?", (1 if active else 0, user_id))
            audit.record(admin_id, "USER", user_id, "ACTIVATE" if active else "DEACTIVATE",
                         {"is_active": user["is_active"]}, {"is_active": 1 if active else 0})

    # ---- settings ------------------------------------------------------------------------------
    def settings(self):
        return SettingsRepository(self.db).all()

    def update_settings(self, form, admin_id):
        errors, values = {}, {}
        for key, (label, kind, minimum, maximum) in SETTINGS.items():
            raw = (form.get(key) or "").strip()
            try:
                if kind == "int":
                    if not raw.isdigit():
                        raise ValueError
                    value = int(raw)
                else:
                    value = Decimal(raw).quantize(Decimal("0.01"))
                if value < minimum or value > maximum:
                    raise ValueError
                # store "30" rather than "30.00" so the defaults and edited values look the same
                values[key] = str(int(value)) if value == int(value) else str(value)
            except (ValueError, InvalidOperation):
                errors[key] = (f"Enter a whole number from {minimum} to {maximum}." if kind == "int"
                               else f"Enter an amount from 0 to {maximum}, for example 30 or 29.50.")
        if errors:
            raise ValidationError(errors)
        repo = SettingsRepository(self.db)
        with transaction():
            old = {r["setting_key"]: r["setting_value"] for r in repo.all()}
            for key, value in values.items():
                repo.set(key, value)
            audit.record(admin_id, "SETTINGS", None, "UPDATE", old, values)
