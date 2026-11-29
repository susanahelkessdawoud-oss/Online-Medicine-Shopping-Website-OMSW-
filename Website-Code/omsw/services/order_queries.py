"""Read-side queries for orders (FR-052, FR-057, FR-058, FR-061, FR-062, FR-035)."""
from datetime import date, timedelta

from ..db import get_db
from ..domain import allowed_next, can_cancel
from ..repositories.products import like_pattern

STATUSES = ("PENDING", "AWAITING_RX", "CONFIRMED", "SHIPPED", "DELIVERED", "CANCELLED")


class OrderQueries:
    def __init__(self):
        self.db = get_db()

    def for_customer(self, user_id):
        return self.db.execute(
            "SELECT o.*, (SELECT SUM(quantity) FROM order_items WHERE order_id = o.order_id) AS units"
            " FROM orders o WHERE user_id = ? ORDER BY o.order_date DESC, o.order_id DESC", (user_id,)).fetchall()

    def customer_summary(self, user_id, recent=3):
        """Customer dashboard: number of orders, number still open, and the most recent orders."""
        orders = self.for_customer(user_id)
        open_orders = [o for o in orders if o["status"] not in ("DELIVERED", "CANCELLED")]
        return {"total": len(orders), "open": len(open_orders), "recent": orders[:recent]}

    def search(self, status=None, date_from=None, date_to=None, customer=None, limit=300):
        sql = ("SELECT o.*, u.full_name, u.email, (SELECT status FROM prescriptions WHERE order_id = o.order_id) AS rx_status"
               " FROM orders o JOIN users u USING(user_id) WHERE 1 = 1")
        params = []
        if status in STATUSES:
            sql += " AND o.status = ?"
            params.append(status)
        if date_from:
            sql += " AND o.order_date >= ?"
            params.append(date_from.isoformat())
        if date_to:
            sql += " AND o.order_date < ?"
            params.append((date_to + timedelta(days=1)).isoformat())
        if customer:
            pat = like_pattern(customer)
            sql += (" AND (u.full_name LIKE ? ESCAPE '\\' OR u.email LIKE ? ESCAPE '\\' OR u.phone LIKE ? ESCAPE '\\'"
                    " OR o.order_number LIKE ? ESCAPE '\\')")
            params += [pat] * 4
        return self.db.execute(sql + " ORDER BY o.order_date DESC, o.order_id DESC LIMIT ?", (*params, limit)).fetchall()

    def detail(self, order_id, user_id=None):
        """Full order for the admin, or for its owner when user_id is given (others get None)."""
        sql = ("SELECT o.*, u.full_name, u.email, u.phone AS account_phone FROM orders o JOIN users u USING(user_id)"
               " WHERE o.order_id = ?")
        params = [order_id]
        if user_id is not None:
            sql += " AND o.user_id = ?"
            params.append(user_id)
        order = self.db.execute(sql, params).fetchone()
        if order is None:
            return None
        items = self.db.execute(
            "SELECT oi.*, p.name, p.requires_prescription, p.dosage_form, ROUND(oi.unit_price * oi.quantity, 2) AS line_total"
            " FROM order_items oi JOIN products p USING(product_id) WHERE oi.order_id = ? ORDER BY oi.order_item_id",
            (order_id,)).fetchall()
        history = self.db.execute(
            "SELECT h.*, u.full_name AS changed_by_name, u.role AS changed_by_role FROM order_status_history h"
            " LEFT JOIN users u ON u.user_id = h.changed_by WHERE h.order_id = ? ORDER BY h.history_id", (order_id,)).fetchall()
        payment = self.db.execute("SELECT * FROM payments WHERE order_id = ?", (order_id,)).fetchone()
        rx = self.db.execute("SELECT r.*, u.full_name AS reviewer FROM prescriptions r LEFT JOIN users u"
                             " ON u.user_id = r.reviewed_by WHERE r.order_id = ?", (order_id,)).fetchone()
        return {"order": order, "items": items, "history": history, "payment": payment, "rx": rx,
                "next_status": allowed_next(order["status"]), "can_cancel": can_cancel(order["status"])}

    def dashboard(self):
        """Admin dashboard figures (FR-009, FR-052, FR-072)."""
        counts = {r["status"]: r["n"] for r in
                  self.db.execute("SELECT status, COUNT(*) AS n FROM orders GROUP BY status")}
        alerts = self.db.execute(
            "SELECT a.*, p.name, i.quantity_in_stock, i.reorder_level FROM stock_alerts a"
            " JOIN products p USING(product_id) JOIN inventory i USING(product_id)"
            " WHERE a.is_resolved = 0 ORDER BY a.created_at").fetchall()
        pending_rx = self.db.execute("SELECT COUNT(*) FROM prescriptions WHERE status = 'PENDING'").fetchone()[0]
        recent = self.db.execute("SELECT o.*, u.full_name FROM orders o JOIN users u USING(user_id)"
                                 " ORDER BY o.order_date DESC, o.order_id DESC LIMIT 8").fetchall()
        return {"counts": counts, "alerts": alerts, "pending_rx": pending_rx, "recent": recent}

    def pending_prescriptions(self):
        return self.db.execute(
            "SELECT r.*, o.order_number, o.order_date, o.total_amount, o.payment_method, u.full_name, u.email,"
            " (SELECT GROUP_CONCAT(p.name || ' × ' || oi.quantity, '; ') FROM order_items oi JOIN products p USING(product_id)"
            "  WHERE oi.order_id = o.order_id AND p.requires_prescription = 1) AS rx_items"
            " FROM prescriptions r JOIN orders o USING(order_id) JOIN users u ON u.user_id = o.user_id"
            " WHERE r.status = 'PENDING' AND o.status = 'AWAITING_RX' ORDER BY r.uploaded_at").fetchall()

    def prescription(self, prescription_id):
        return self.db.execute("SELECT * FROM prescriptions WHERE prescription_id = ?", (prescription_id,)).fetchone()


def parse_date(raw):
    try:
        return date.fromisoformat(raw) if raw else None
    except ValueError:
        return None
