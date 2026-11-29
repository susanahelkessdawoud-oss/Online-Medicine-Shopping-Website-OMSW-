"""InventoryService — every stock change goes through here (FR-069..FR-071, FR-074, NFR-027).

reduce_stock / restore_stock run inside the caller's transaction (checkout, cancellation, prescription rejection),
so stock and order changes commit or roll back together.
"""
from .. import clock
from ..db import get_db, transaction
from . import audit
from .alerts import default_observers
from .validation import ValidationError


class InsufficientStock(Exception):
    def __init__(self, product_id, requested, available, name=""):
        super().__init__(f"Only {available} of {name or product_id} available, {requested} requested")
        self.product_id, self.requested, self.available, self.name = product_id, requested, available, name


class InventoryService:
    def __init__(self, observers=None):
        self.db = get_db()
        self.observers = observers if observers is not None else default_observers()

    def _row(self, product_id):
        return self.db.execute("SELECT i.*, p.name FROM inventory i JOIN products p USING(product_id)"
                               " WHERE product_id = ?", (product_id,)).fetchone()

    def _changed(self, product_id, before_qty, after_qty, action, user_id, note=None):
        new = {"quantity_in_stock": after_qty}
        if note:
            new["note"] = note
        audit.record(user_id, "INVENTORY", product_id, action, {"quantity_in_stock": before_qty}, new, conn=self.db)
        for observer in self.observers:
            observer.on_stock_changed(self.db, product_id)

    def reduce_stock(self, items, user_id, note=None):
        """items: iterable of (product_id, quantity). Raises InsufficientStock; the caller's transaction rolls back."""
        with transaction():
            for product_id, qty in items:
                row = self._row(product_id)
                # Conditional decrement: never below zero even with concurrent orders (NFR-027).
                cur = self.db.execute(
                    "UPDATE inventory SET quantity_in_stock = quantity_in_stock - ?, updated_at = ?"
                    " WHERE product_id = ? AND quantity_in_stock >= ?",
                    (qty, clock.iso(clock.now()), product_id, qty))
                if cur.rowcount != 1:
                    raise InsufficientStock(product_id, qty, row["quantity_in_stock"] if row else 0,
                                            row["name"] if row else "")
                self._changed(product_id, row["quantity_in_stock"], row["quantity_in_stock"] - qty, "STOCK_OUT",
                              user_id, note)

    def restore_stock(self, items, user_id, note=None):
        with transaction():
            for product_id, qty in items:
                row = self._row(product_id)
                self.db.execute("UPDATE inventory SET quantity_in_stock = quantity_in_stock + ?, updated_at = ?"
                                " WHERE product_id = ?", (qty, clock.iso(clock.now()), product_id))
                self._changed(product_id, row["quantity_in_stock"], row["quantity_in_stock"] + qty, "STOCK_RETURN",
                              user_id, note)

    def restock(self, product_id, raw_qty, admin_id) -> int:
        """FR-070: positive received quantity only. Returns the new stock level."""
        try:
            qty = int(str(raw_qty).strip())
        except ValueError:
            qty = 0
        if qty <= 0 or qty > 100000:
            raise ValidationError({f"qty{product_id}": "Enter the received quantity as a positive whole number."})
        with transaction():
            row = self._row(product_id)
            if row is None:
                raise LookupError(product_id)
            self.db.execute("UPDATE inventory SET quantity_in_stock = quantity_in_stock + ?, updated_at = ?"
                            " WHERE product_id = ?", (qty, clock.iso(clock.now()), product_id))
            self._changed(product_id, row["quantity_in_stock"], row["quantity_in_stock"] + qty, "RESTOCK", admin_id)
        return row["quantity_in_stock"] + qty

    def overview(self):
        return self.db.execute(
            "SELECT p.product_id, p.name, p.is_active, p.requires_prescription, i.quantity_in_stock, i.reorder_level,"
            " i.expiry_date, a.alert_id AS open_alert, a.created_at AS alert_since"
            " FROM products p JOIN inventory i USING(product_id)"
            " LEFT JOIN stock_alerts a ON a.product_id = p.product_id AND a.is_resolved = 0"
            " ORDER BY (i.quantity_in_stock <= i.reorder_level) DESC, p.name").fetchall()
