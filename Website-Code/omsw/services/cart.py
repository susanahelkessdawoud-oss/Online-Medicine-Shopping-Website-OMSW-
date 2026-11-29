"""CartService — persistent cart per customer and the bill (UC-05, UC-13; FR-026..FR-033, BR-3, BR-4, BR-8)."""
from ..db import get_db, transaction
from ..domain import bill as compute_bill
from ..domain import money
from ..repositories.settings import SettingsRepository
from .catalog import CatalogService, today
from .validation import ValidationError


class QuantityExceeded(Exception):
    def __init__(self, allowed: int, reason: str):
        super().__init__(f"You can order at most {allowed}")
        self.allowed, self.reason = allowed, reason


LINES_SQL = """
SELECT ci.product_id, ci.quantity, p.name, p.price, p.requires_prescription, p.is_active, p.image_url,
       p.dosage_form, i.quantity_in_stock, i.expiry_date, i.reorder_level
FROM carts c
JOIN cart_items ci ON ci.cart_id = c.cart_id
JOIN products p ON p.product_id = ci.product_id
JOIN inventory i ON i.product_id = ci.product_id
WHERE c.user_id = ?
ORDER BY ci.cart_item_id
"""


def line_problem(line, max_qty, on=None):
    """Why a cart line cannot be ordered right now, or None (FR-038)."""
    on = on or today()
    if not line["is_active"]:
        return "This product is no longer sold. Remove it to continue."
    if line["expiry_date"] and str(line["expiry_date"]) < on.isoformat():
        return "This product has passed its expiry date and cannot be sold. Remove it to continue."
    if line["quantity_in_stock"] <= 0:
        return "Out of stock. Remove it to continue."
    if line["quantity"] > line["quantity_in_stock"]:
        return f"Only {line['quantity_in_stock']} available. Lower the quantity to continue."
    if line["quantity"] > max_qty:
        return f"At most {max_qty} units per product."
    return None


def parse_qty(raw) -> int:
    try:
        qty = int(str(raw).strip())
    except ValueError:
        qty = 0
    if qty < 1:
        raise ValidationError({"quantity": "Enter a quantity of 1 or more."})
    return qty


class CartService:
    def __init__(self):
        self.db = get_db()
        self.settings = SettingsRepository(self.db)

    @property
    def max_qty(self) -> int:
        return self.settings.get_int("max_qty_per_product")

    def cart_id(self, user_id) -> int:
        row = self.db.execute("SELECT cart_id FROM carts WHERE user_id = ?", (user_id,)).fetchone()
        if row:
            return row[0]
        with transaction():
            return self.db.execute("INSERT INTO carts (user_id) VALUES (?)", (user_id,)).lastrowid

    def lines(self, user_id):
        max_qty = self.max_qty
        out = []
        for r in self.db.execute(LINES_SQL, (user_id,)).fetchall():
            line = dict(r)
            line["price"] = money(line["price"])
            line["line_total"] = money(line["price"] * line["quantity"])
            line["problem"] = line_problem(line, max_qty)
            out.append(line)
        return out

    def bill(self, lines):
        return compute_bill([(l["price"], l["quantity"]) for l in lines],
                            self.settings.get_decimal("delivery_fee"),
                            self.settings.get_decimal("free_delivery_threshold"))

    def _check(self, product, total_qty):
        allowed = min(product["quantity_in_stock"], self.max_qty)
        if total_qty > allowed:
            reason = "in stock" if product["quantity_in_stock"] < self.max_qty else "per product per order"
            raise QuantityExceeded(allowed, reason)

    def add_item(self, user_id, product_id, raw_qty):
        product = CatalogService().product(product_id)
        if product is None:
            raise LookupError(product_id)
        qty = parse_qty(raw_qty)
        cid = self.cart_id(user_id)
        with transaction():
            row = self.db.execute("SELECT quantity FROM cart_items WHERE cart_id = ? AND product_id = ?",
                                  (cid, product_id)).fetchone()
            current = row[0] if row else 0
            self._check(product, current + qty)
            if row:
                self.db.execute("UPDATE cart_items SET quantity = ? WHERE cart_id = ? AND product_id = ?",
                                (current + qty, cid, product_id))
            else:
                self.db.execute("INSERT INTO cart_items (cart_id, product_id, quantity) VALUES (?, ?, ?)",
                                (cid, product_id, qty))
            self.db.execute("UPDATE carts SET updated_at = CURRENT_TIMESTAMP WHERE cart_id = ?", (cid,))
        return product

    def set_quantity(self, user_id, product_id, raw_qty):
        qty = parse_qty(raw_qty)
        product = CatalogService().product(product_id)
        if product is None:
            raise LookupError(product_id)
        self._check(product, qty)
        with transaction():
            cur = self.db.execute("UPDATE cart_items SET quantity = ? WHERE product_id = ? AND cart_id ="
                                  " (SELECT cart_id FROM carts WHERE user_id = ?)", (qty, product_id, user_id))
            if cur.rowcount == 0:
                raise LookupError(product_id)

    def remove(self, user_id, product_id):
        with transaction():
            self.db.execute("DELETE FROM cart_items WHERE product_id = ? AND cart_id ="
                            " (SELECT cart_id FROM carts WHERE user_id = ?)", (product_id, user_id))

    def count(self, user_id) -> int:
        row = self.db.execute("SELECT COALESCE(SUM(ci.quantity), 0) FROM cart_items ci JOIN carts c USING(cart_id)"
                              " WHERE c.user_id = ?", (user_id,)).fetchone()
        return row[0]
