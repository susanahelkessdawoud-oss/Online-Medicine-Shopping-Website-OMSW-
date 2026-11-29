"""Order life-cycle after placement (SM-01): prescription review, admin status changes, cancellation.
FR-046, FR-047, FR-054..FR-060, FR-063, FR-079, BR-1, BR-2, BR-6, BR-7, NFR-004, NFR-007.

Every change: one transaction, a status-history row with user, time and note, stock restored where needed,
card refunds through IPaymentGateway, and a customer e-mail sent after commit.
"""
from flask import current_app

from .. import clock
from ..db import get_db, transaction
from ..domain import allowed_next, can_cancel
from . import notifications
from .inventory import InventoryService
from .validation import ValidationError


class InvalidTransition(Exception):
    pass


class OrderLifecycle:
    def __init__(self):
        self.db = get_db()
        self.gateway = current_app.extensions["payment_gateway"]

    # ---- helpers -------------------------------------------------------------------------------
    def _order(self, order_id):
        row = self.db.execute("SELECT o.*, u.email, u.full_name FROM orders o JOIN users u USING(user_id)"
                              " WHERE o.order_id = ?", (order_id,)).fetchone()
        if row is None:
            raise LookupError(order_id)
        return row

    def _set_status(self, order, status, by, note=None, reason=None):
        now = clock.iso(clock.now())
        cur = self.db.execute("UPDATE orders SET status = ? WHERE order_id = ? AND status = ?",
                              (status, order["order_id"], order["status"]))
        if cur.rowcount != 1:                         # someone changed it first
            raise InvalidTransition("The order was changed by someone else. Reload the page.")
        self.db.execute("INSERT INTO order_status_history (order_id, status, changed_by, changed_at, note)"
                        " VALUES (?, ?, ?, ?, ?)", (order["order_id"], status, by, now, note))
        from ..formatting import status_badge
        label = status_badge(status)["label"]
        notifications.send_after_commit("status_changed", order["email"],
                                        f"Order {order['order_number']} is now {label.lower()}",
                                        name=order["full_name"], number=order["order_number"], label=label,
                                        status=status, reason=reason, order_id=order["order_id"])

    def _items(self, order_id):
        return [(r["product_id"], r["quantity"]) for r in
                self.db.execute("SELECT product_id, quantity FROM order_items WHERE order_id = ?", (order_id,))]

    def _cancel(self, order, by, note, reason_for_email=None):
        """CANCELLED + restore stock + refund a card payment, inside the caller's transaction (FR-047, FR-063)."""
        InventoryService().restore_stock(self._items(order["order_id"]), by, note=f"Order {order['order_number']} cancelled")
        pay = self.db.execute("SELECT * FROM payments WHERE order_id = ?", (order["order_id"],)).fetchone()
        if pay is not None and pay["method"] == "CARD" and pay["status"] == "PAID":
            if not self.gateway.refund(pay["transaction_ref"], pay["amount"]):
                raise InvalidTransition("The payment gateway did not accept the refund. Nothing was changed; try again.")
            self.db.execute("UPDATE payments SET status = 'REFUNDED' WHERE payment_id = ?", (pay["payment_id"],))
        self._set_status(order, "CANCELLED", by, note, reason_for_email)

    # ---- prescription review (UC-11) -----------------------------------------------------------
    def _pending_rx(self, order_id):
        order = self._order(order_id)
        rx = self.db.execute("SELECT * FROM prescriptions WHERE order_id = ?", (order_id,)).fetchone()
        if rx is None or rx["status"] != "PENDING" or order["status"] != "AWAITING_RX":
            raise InvalidTransition("This prescription has already been reviewed or the order is no longer waiting.")
        return order, rx

    def approve_prescription(self, order_id, admin_id):
        with transaction():
            order, rx = self._pending_rx(order_id)
            self.db.execute("UPDATE prescriptions SET status = 'APPROVED', reviewed_by = ?, reviewed_at = ?"
                            " WHERE prescription_id = ?", (admin_id, clock.iso(clock.now()), rx["prescription_id"]))
            self._set_status(order, "CONFIRMED", admin_id, "Prescription approved")       # FR-054, the only way out

    def reject_prescription(self, order_id, admin_id, reason):
        reason = (reason or "").strip()
        if not reason:                                                                  # BR-6
            raise ValidationError({"reason": "Write the reason for the rejection. The customer will see it."})
        with transaction():
            order, rx = self._pending_rx(order_id)
            self.db.execute("UPDATE prescriptions SET status = 'REJECTED', reviewed_by = ?, reviewed_at = ?,"
                            " review_note = ? WHERE prescription_id = ?",
                            (admin_id, clock.iso(clock.now()), reason[:255], rx["prescription_id"]))
            self._cancel(order, admin_id, f"Prescription rejected: {reason[:200]}", reason)   # FR-055

    # ---- admin processing (UC-10) --------------------------------------------------------------
    def advance(self, order_id, admin_id, target, note=None):
        with transaction():
            order = self._order(order_id)
            if order["status"] == "AWAITING_RX":                                         # FR-056, NFR-004
                raise InvalidTransition("This order waits for prescription review. Approve or reject the "
                                        "prescription instead.")
            expected = allowed_next(order["status"])
            if expected is None or target != expected:                                   # FR-059
                raise InvalidTransition(f"An order that is {order['status'].lower().replace('_', ' ')} can only "
                                        f"move to {expected.lower() if expected else 'no other status'}.")
            if target == "DELIVERED" and order["payment_method"] == "CASH_ON_DELIVERY":      # FR-046
                self.db.execute("INSERT INTO payments (order_id, amount, method, status, paid_at)"
                                " VALUES (?, ?, 'CASH_ON_DELIVERY', 'PAID', ?)",
                                (order_id, order["total_amount"], clock.iso(clock.now())))
            self._set_status(order, target, admin_id, (note or "").strip()[:255] or None)

    def admin_cancel(self, order_id, admin_id, reason):
        reason = (reason or "").strip()
        if not reason:                                                                  # NFR-007
            raise ValidationError({"reason": "Write the reason for cancelling. The customer will see it."})
        with transaction():
            order = self._order(order_id)
            if not can_cancel(order["status"]):
                raise InvalidTransition("Orders that are shipped, delivered or already cancelled cannot be cancelled.")
            self._cancel(order, admin_id, f"Cancelled by pharmacy: {reason[:200]}", reason)

    # ---- customer cancellation (UC-16) ---------------------------------------------------------
    def customer_cancel(self, order_id, user_id, reason=None):
        with transaction():
            order = self._order(order_id)
            if order["user_id"] != user_id:
                raise LookupError(order_id)                                             # NFR-013
            if not can_cancel(order["status"]):                                         # BR-2
                raise InvalidTransition("This order has already shipped and can no longer be cancelled.")
            note = (reason or "").strip()[:255] or "Cancelled by customer"
            self._cancel(order, user_id, note)
