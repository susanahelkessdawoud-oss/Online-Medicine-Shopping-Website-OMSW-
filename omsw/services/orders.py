"""OrderService — placing orders (UC-06, UC-07; FR-034..FR-046, FR-078, BR-7, BR-9, NFR-006).

Placement order of steps:
 1. re-check every cart line (FR-038) and the prescription upload (FR-039) before anything is charged;
 2. authorise a card payment (BR-9: before the order exists, a decline creates nothing);
 3. in ONE transaction: re-check lines and total, create order + items, reduce stock, record the card payment,
    record the prescription, add the first status-history entry and empty the cart (FR-040, NFR-006);
 4. if step 3 fails after a card was authorised, the authorisation is reversed through the gateway;
 5. the confirmation e-mail is queued and sent only after commit (FR-078, NFR-026).
"""
import os
import secrets

from flask import current_app

from .. import clock
from ..adapters.payment_gateway import CardDetails
from ..db import get_db, transaction
from ..domain import luhn_ok, money
from ..repositories.users import UserRepository
from . import notifications
from .cart import CartService
from .inventory import InsufficientStock, InventoryService
from .prescriptions import read_upload, store
from .validation import ValidationError

METHODS = ("CARD", "CASH_ON_DELIVERY")


class ItemsUnavailable(Exception):
    def __init__(self, problems: dict):
        super().__init__("Some cart items cannot be ordered")
        self.problems = problems                  # product_id -> message


class PaymentDeclined(Exception):
    pass


class EmptyCart(Exception):
    pass


def parse_card(form) -> CardDetails:
    errors = {}
    number = "".join(ch for ch in (form.get("card_number") or "") if ch.isdigit())
    if not (13 <= len(number) <= 19) or not luhn_ok(number):
        errors["card_number"] = "Enter a valid card number."
    holder = (form.get("card_name") or "").strip()
    if not holder:
        errors["card_name"] = "Enter the name shown on the card."
    month = year = 0
    exp = (form.get("card_expiry") or "").replace(" ", "")
    try:
        m, y = exp.split("/")
        month, year = int(m), 2000 + int(y) if len(y) == 2 else int(y)
        today = clock.today()
        if not 1 <= month <= 12 or (year, month) < (today.year, today.month):
            raise ValueError
    except ValueError:
        errors["card_expiry"] = "Enter a valid expiry date (MM/YY) that has not passed."
    cvc = (form.get("card_cvc") or "").strip()
    if not (cvc.isdigit() and len(cvc) in (3, 4)):
        errors["card_cvc"] = "Enter the 3- or 4-digit security code."
    if errors:
        raise ValidationError(errors)
    return CardDetails(holder, number, month, year, cvc)


class OrderService:
    def __init__(self):
        self.db = get_db()
        self.cart = CartService()
        self.gateway = current_app.extensions["payment_gateway"]

    # ---- helpers -------------------------------------------------------------------------------
    def _checked_lines(self, user_id):
        lines = self.cart.lines(user_id)
        if not lines:
            raise EmptyCart()
        problems = {l["product_id"]: l["problem"] for l in lines if l["problem"]}
        if problems:
            raise ItemsUnavailable(problems)
        return lines

    def _next_order_number(self) -> str:
        year = clock.today().year
        prefix = f"OMS-{year}-"
        row = self.db.execute("SELECT MAX(CAST(SUBSTR(order_number, 10) AS INTEGER)) FROM orders"
                              " WHERE order_number LIKE ?", (prefix + "%",)).fetchone()
        return f"{prefix}{(row[0] or 0) + 1:06d}"

    # ---- placement -----------------------------------------------------------------------------
    def place_order(self, user_id, form, files):
        method = form.get("payment_method")
        errors = {}
        if method not in METHODS:
            errors["payment_method"] = "Choose a payment method."
        try:
            address_id = int(form.get("address_id") or 0)
        except ValueError:
            address_id = 0
        address = UserRepository(self.db).address(user_id, address_id)        # own addresses only (NFR-013)
        if address is None:
            errors["address_id"] = "Choose one of your delivery addresses."
        lines = self._checked_lines(user_id)                                    # FR-038
        needs_rx = any(l["requires_prescription"] for l in lines)
        upload = None
        if needs_rx:                                                             # FR-039
            try:
                upload = read_upload(files.get("prescription"))
            except ValidationError as exc:
                errors.update(exc.errors)
        card = None
        if method == "CARD":
            try:
                card = parse_card(form)
            except ValidationError as exc:
                errors.update(exc.errors)
        if errors:
            raise ValidationError(errors)

        expected = self.cart.bill(lines)
        auth = None
        if card is not None:                                                     # BR-9, FR-044
            auth = self.gateway.authorize(expected.total, card, reference=f"user{user_id}-{secrets.token_hex(4)}")
            if not auth.approved:
                raise PaymentDeclined(auth.message or "Payment declined")        # FR-045: nothing created

        stored_name = store().save(upload.data) if upload else None
        try:
            order_id = self._create(user_id, address, method, auth, expected, upload, stored_name)
        except BaseException:
            if auth is not None:
                self.gateway.refund(auth.transaction_ref, expected.total)       # reverse the authorisation
            if stored_name:
                try:
                    os.remove(os.path.join(current_app.config["UPLOAD_FOLDER"], stored_name))
                except OSError:
                    pass
            raise
        return self.db.execute("SELECT * FROM orders WHERE order_id = ?", (order_id,)).fetchone()

    def _create(self, user_id, address, method, auth, expected, upload, stored_name):
        with transaction():
            lines = self._checked_lines(user_id)                                 # re-check under the write lock
            b = self.cart.bill(lines)
            if b.total != expected.total:
                raise ItemsUnavailable({l["product_id"]: "The price changed. Review your cart." for l in lines})
            needs_rx = any(l["requires_prescription"] for l in lines)
            if needs_rx and upload is None:
                raise ValidationError({"prescription": "Upload the prescription to continue."})
            status = "AWAITING_RX" if needs_rx else "PENDING"                    # FR-041
            now = clock.iso(clock.now())
            number = self._next_order_number()
            order_id = self.db.execute(
                "INSERT INTO orders (order_number, user_id, order_date, status, payment_method, shipping_address,"
                " shipping_phone, subtotal, delivery_fee, total_amount) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (number, user_id, now, status, method, f"{address['street']}, {address['city']}",
                 address["phone"] or UserRepository(self.db).by_id(user_id)["phone"],
                 str(b.subtotal), str(b.delivery_fee), str(b.total))).lastrowid
            for l in lines:                                                      # FR-034: frozen unit price
                self.db.execute("INSERT INTO order_items (order_id, product_id, quantity, unit_price) VALUES (?, ?, ?, ?)",
                                (order_id, l["product_id"], l["quantity"], str(l["price"])))
            InventoryService().reduce_stock([(l["product_id"], l["quantity"]) for l in lines], user_id,
                                            note=f"Order {number}")              # FR-071
            if auth is not None:                                                 # FR-044, BR-7
                self.db.execute("INSERT INTO payments (order_id, amount, method, status, transaction_ref, paid_at)"
                                " VALUES (?, ?, 'CARD', 'PAID', ?, ?)", (order_id, str(b.total), auth.transaction_ref, now))
            if upload is not None:                                               # FR-048
                self.db.execute("INSERT INTO prescriptions (order_id, user_id, file_url, original_name, content_type,"
                                " uploaded_at, status) VALUES (?, ?, ?, ?, ?, ?, 'PENDING')",
                                (order_id, user_id, stored_name, upload.original_name, upload.content_type, now))
            self.db.execute("INSERT INTO order_status_history (order_id, status, changed_by, changed_at, note)"
                            " VALUES (?, ?, ?, ?, ?)", (order_id, status, user_id, now, "Order placed"))
            self.db.execute("DELETE FROM cart_items WHERE cart_id = (SELECT cart_id FROM carts WHERE user_id = ?)",
                            (user_id,))
            user = UserRepository(self.db).by_id(user_id)
            notifications.send_after_commit(
                "order_placed", user["email"], f"Order {number} received", name=user["full_name"], number=number,
                lines=lines, bill=b, method=method, status=status, address=f"{address['street']}, {address['city']}",
                order_id=order_id)
        return order_id

    def get_for_customer(self, user_id, order_id):
        return self.db.execute("SELECT * FROM orders WHERE order_id = ? AND user_id = ?", (order_id, user_id)).fetchone()


__all__ = ["OrderService", "ItemsUnavailable", "PaymentDeclined", "EmptyCart", "InsufficientStock", "parse_card"]
