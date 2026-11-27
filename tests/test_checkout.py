"""Task 7b — checkout, order placement and card payment (FR-034..FR-046, FR-078, BR-7, BR-9, NFR-006, NFR-011,
NFR-026, NFR-027). TC-27..TC-33, TC-52, TC-56, TC-60."""
import io
import logging
import re
import threading
from datetime import date, timedelta

import pytest

from omsw.db import get_db
from tests.conftest import login, make_address, make_category, make_product, make_user, post_form

APPROVE, DECLINE = "4242424242424242", "4000000000000002"
PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"


@pytest.fixture
def shop(app):
    cat = make_category(app)
    return {"para": make_product(app, cat, "Paracetamol 500 mg", "45.00", stock=50),
            "amox": make_product(app, cat, "Amoxicillin 500 mg", "120.00", stock=30, rx=True),
            "last": make_product(app, cat, "Last Unit Drops", "80.00", stock=1)}


@pytest.fixture
def customer(app, client):
    uid = make_user(app)
    aid = make_address(app, uid)
    login(client)
    return {"id": uid, "address": aid}


def add(client, pid, qty=1):
    return post_form(client, f"/cart/add/{pid}", {"quantity": str(qty)}, get_url=f"/product/{pid}")


def checkout(client, address_id, method="CASH_ON_DELIVERY", card=None, rx=None):
    data = {"address_id": str(address_id), "payment_method": method}
    if card:
        data.update({"card_name": "Test Customer", "card_number": card, "card_expiry": "12/30", "card_cvc": "123"})
    kw = {}
    if rx is not None:
        data["prescription"] = (io.BytesIO(rx[0]), rx[1])
        kw["content_type"] = "multipart/form-data"
    return post_form(client, "/checkout", data, **kw)


def one(app, sql, *args):
    with app.app_context():
        return get_db().execute(sql, args).fetchone()


def count(app, table):
    return one(app, f"SELECT COUNT(*) FROM {table}")[0]


def stock(app, pid):
    return one(app, "SELECT quantity_in_stock FROM inventory WHERE product_id = ?", pid)[0]


def test_checkout_with_empty_cart_is_refused(app, client, customer):
    r = client.get("/checkout")
    assert r.status_code == 302 and r.headers["Location"] == "/cart"


def test_checkout_page_lists_addresses_and_methods(app, client, shop, customer):
    add(client, shop["para"])
    html = client.get("/checkout").get_data(as_text=True)
    assert "12 Tahrir St" in html and "Cash on delivery" in html and "Credit card" in html
    assert 'name="prescription"' not in html                      # no Rx item -> no upload field


def test_cash_on_delivery_order(app, client, shop, customer, outbox):
    add(client, shop["para"], 2)
    r = checkout(client, customer["address"])
    assert r.status_code == 302
    o = one(app, "SELECT * FROM orders")
    assert re.fullmatch(rf"OMS-{date.today().year}-\d{{6}}", o["order_number"])
    assert (o["status"], o["payment_method"], o["subtotal"], o["delivery_fee"], o["total_amount"]) == \
           ("PENDING", "CASH_ON_DELIVERY", 90.0, 30.0, 120.0)
    assert o["shipping_address"] == "12 Tahrir St, Cairo" and o["shipping_phone"] == "01000000000"
    item = one(app, "SELECT * FROM order_items")
    assert (item["quantity"], item["unit_price"]) == (2, 45.0)
    assert stock(app, shop["para"]) == 48
    assert count(app, "cart_items") == 0 and count(app, "payments") == 0           # FR-046
    assert one(app, "SELECT status FROM order_status_history")[0] == "PENDING"
    mail = [m for m in outbox if m.to == "cust@example.com"][-1]
    assert o["order_number"] in mail.subject and "Paracetamol 500 mg" in mail.body and "120.00 EGP" in mail.body
    page = client.get(r.headers["Location"]).get_data(as_text=True)
    assert o["order_number"] in page


def test_order_numbers_are_unique_and_sequential(app, client, shop, customer):
    for _ in range(2):
        add(client, shop["para"])
        checkout(client, customer["address"])
    with app.app_context():
        nums = [r[0] for r in get_db().execute("SELECT order_number FROM orders ORDER BY order_id")]
    assert len(set(nums)) == 2 and int(nums[1][-6:]) == int(nums[0][-6:]) + 1


def test_card_payment_approved(app, client, shop, customer, caplog):
    caplog.set_level(logging.DEBUG)
    add(client, shop["para"], 1)
    r = checkout(client, customer["address"], "CARD", card=APPROVE)
    assert r.status_code == 302
    p = one(app, "SELECT * FROM payments")
    o = one(app, "SELECT * FROM orders")
    assert (p["order_id"], p["method"], p["status"], p["amount"]) == (o["order_id"], "CARD", "PAID", 75.0)
    assert p["transaction_ref"] and p["paid_at"]
    with open(app.config["DATABASE"], "rb") as fh:                                  # NFR-011
        raw = fh.read()
    assert APPROVE.encode() not in raw
    assert APPROVE not in caplog.text


def test_card_declined_creates_no_order(app, client, shop, customer):
    add(client, shop["para"], 2)
    r = checkout(client, customer["address"], "CARD", card=DECLINE)
    assert r.status_code == 402 and "Payment declined" in r.get_data(as_text=True)
    assert count(app, "orders") == 0 and count(app, "payments") == 0
    assert stock(app, shop["para"]) == 50 and count(app, "cart_items") == 1


def test_invalid_card_number_is_rejected_before_gateway(app, client, shop, customer):
    add(client, shop["para"])
    r = checkout(client, customer["address"], "CARD", card="1234 5678")
    assert r.status_code == 400 and "card number" in r.get_data(as_text=True).lower()
    assert count(app, "orders") == 0


def test_address_of_another_customer_is_refused(app, client, shop, customer):
    other = make_user(app, email="other@example.com")
    foreign = make_address(app, other, street="99 Other St")
    add(client, shop["para"])
    r = checkout(client, foreign)
    assert r.status_code == 400 and count(app, "orders") == 0


def test_rx_item_without_prescription_is_refused(app, client, shop, customer):
    add(client, shop["amox"])
    html = client.get("/checkout").get_data(as_text=True)
    assert 'name="prescription"' in html
    r = checkout(client, customer["address"])
    assert r.status_code == 400 and "Upload the prescription" in r.get_data(as_text=True)
    assert count(app, "orders") == 0


def test_rx_order_awaits_prescription(app, client, shop, customer):
    add(client, shop["amox"])
    add(client, shop["para"])
    r = checkout(client, customer["address"], rx=(PDF, "rx.pdf"))
    assert r.status_code == 302
    o = one(app, "SELECT * FROM orders")
    rx = one(app, "SELECT * FROM prescriptions")
    assert o["status"] == "AWAITING_RX" and rx["order_id"] == o["order_id"] and rx["status"] == "PENDING"


def test_expired_or_removed_item_is_refused_at_checkout(app, client, shop, customer):
    add(client, shop["para"])
    with app.app_context():
        get_db().execute("UPDATE inventory SET expiry_date = ? WHERE product_id = ?",
                         ((date.today() - timedelta(days=2)).isoformat(), shop["para"]))
    r = checkout(client, customer["address"])
    assert r.status_code == 409 and "Paracetamol 500 mg" in r.get_data(as_text=True)
    assert count(app, "orders") == 0 and stock(app, shop["para"]) == 50


def test_stock_dropping_below_cart_quantity_is_refused(app, client, shop, customer):
    add(client, shop["para"], 5)
    with app.app_context():
        get_db().execute("UPDATE inventory SET quantity_in_stock = 3 WHERE product_id = ?", (shop["para"],))
    r = checkout(client, customer["address"])
    assert r.status_code == 409 and "Only 3 available" in r.get_data(as_text=True)
    assert count(app, "orders") == 0


def test_email_failure_does_not_block_order(app, client, shop, customer):
    class Failing:
        messages = []

        def send(self, *a):
            raise OSError("SMTP down")
    app.extensions["notifier"] = Failing()
    add(client, shop["para"])
    assert checkout(client, customer["address"]).status_code == 302
    assert count(app, "orders") == 1


def test_concurrent_orders_for_last_unit(app, shop):
    """Two customers race for the last unit: exactly one order, stock 0 (NFR-027, TC-60)."""
    clients = []
    for i in range(2):
        uid = make_user(app, email=f"c{i}@example.com")
        aid = make_address(app, uid)
        c = app.test_client()
        login(c, email=f"c{i}@example.com")
        add(c, shop["last"])
        clients.append((c, aid))
    codes = []
    barrier = threading.Barrier(2)

    def go(c, aid):
        barrier.wait()
        codes.append(checkout(c, aid).status_code)

    threads = [threading.Thread(target=go, args=pair) for pair in clients]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(codes) == [302, 409] and count(app, "orders") == 1 and stock(app, shop["last"]) == 0


def test_gateway_refund_when_order_cannot_be_saved(app, client, shop, customer, monkeypatch):
    """Card authorised, then the stock reduction inside the transaction fails: no order, authorisation reversed."""
    from omsw.services import inventory
    gw = app.extensions["payment_gateway"]

    def fail(self, items, user_id, note=None):
        raise inventory.InsufficientStock(shop["para"], 1, 0, "Paracetamol 500 mg")
    monkeypatch.setattr(inventory.InventoryService, "reduce_stock", fail)
    add(client, shop["para"])
    r = checkout(client, customer["address"], "CARD", card=APPROVE)
    assert r.status_code == 409 and count(app, "orders") == 0 and count(app, "payments") == 0
    assert len(gw.transactions) == 1 and all(t["refunded"] for t in gw.transactions.values())
