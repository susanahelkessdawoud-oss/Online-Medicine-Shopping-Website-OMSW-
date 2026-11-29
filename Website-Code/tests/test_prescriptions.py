"""Task 8 — prescription upload and pharmacist review (FR-048..FR-056, FR-079, BR-1, BR-6, NFR-004, NFR-016).
TC-30, TC-36..TC-40."""
import io
import os

import pytest

from omsw.db import get_db
from tests.conftest import login, make_address, make_category, make_product, make_user, post_form

PDF = b"%PDF-1.4\n% test prescription\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
APPROVE = "4242424242424242"


@pytest.fixture
def setup(app):
    cat = make_category(app)
    amox = make_product(app, cat, "Amoxicillin 500 mg", "120.00", stock=30, rx=True)
    para = make_product(app, cat, "Paracetamol 500 mg", "45.00", stock=50)
    cust = make_user(app)
    addr = make_address(app, cust)
    make_user(app, email="admin@example.com", role="ADMIN")
    return {"amox": amox, "para": para, "cust": cust, "addr": addr}


def place_rx_order(app, setup, card=False, rx=(PDF, "rx.pdf"), email="cust@example.com"):
    c = app.test_client()
    login(c, email=email)
    post_form(c, f"/cart/add/{setup['amox']}", {"quantity": "2"}, get_url=f"/product/{setup['amox']}")
    data = {"address_id": str(setup["addr"]), "payment_method": "CARD" if card else "CASH_ON_DELIVERY",
            "prescription": (io.BytesIO(rx[0]), rx[1])}
    if card:
        data.update({"card_name": "T C", "card_number": APPROVE, "card_expiry": "12/30", "card_cvc": "123"})
    r = post_form(c, "/checkout", data, content_type="multipart/form-data")
    return c, r


def admin_client(app):
    c = app.test_client()
    login(c, email="admin@example.com")
    return c


def row(app, sql, *args):
    with app.app_context():
        return get_db().execute(sql, args).fetchone()


@pytest.mark.parametrize("content, name, message", [
    (b"GIF89a....", "rx.gif", "JPG, PNG or PDF"),
    (b"MZ\x90\x00 executable", "rx.pdf", "JPG, PNG or PDF"),
    (b"%PDF-" + b"0" * (5 * 1024 * 1024 + 1), "big.pdf", "larger than 5 MB"),
])
def test_disallowed_prescription_files_refused(app, setup, content, name, message):
    _, r = place_rx_order(app, setup, rx=(content, name))
    assert r.status_code in (400, 413) and message in r.get_data(as_text=True)
    assert row(app, "SELECT COUNT(*) FROM orders")[0] == 0


def test_prescription_is_encrypted_at_rest_and_decrypts(app, setup):
    _, r = place_rx_order(app, setup)
    assert r.status_code == 302
    rx = row(app, "SELECT * FROM prescriptions")
    path = os.path.join(app.config["UPLOAD_FOLDER"], rx["file_url"])
    with open(path, "rb") as fh:
        on_disk = fh.read()
    assert on_disk != PDF and b"test prescription" not in on_disk
    a = admin_client(app)
    resp = a.get(f"/prescriptions/{rx['prescription_id']}/file")
    assert resp.status_code == 200 and resp.data == PDF and resp.mimetype == "application/pdf"
    assert "no-store" in resp.headers["Cache-Control"]


def test_only_owner_and_admin_can_open_prescription(app, setup):
    owner, _ = place_rx_order(app, setup)
    rx = row(app, "SELECT * FROM prescriptions")
    url = f"/prescriptions/{rx['prescription_id']}/file"
    assert owner.get(url).status_code == 200
    make_user(app, email="other@example.com")
    other = app.test_client()
    login(other, email="other@example.com")
    assert other.get(url).status_code == 404
    assert app.test_client().get(url).status_code == 302


def test_admin_queue_lists_pending_prescriptions(app, setup):
    place_rx_order(app, setup)
    html = admin_client(app).get("/admin/prescriptions").get_data(as_text=True)
    order = row(app, "SELECT * FROM orders")
    assert order["order_number"] in html and "Amoxicillin 500 mg" in html


def test_approve(app, setup, outbox):
    place_rx_order(app, setup)
    order = row(app, "SELECT * FROM orders")
    a = admin_client(app)
    r = post_form(a, f"/admin/prescriptions/{order['order_id']}/approve", {}, get_url="/admin/prescriptions")
    assert r.status_code == 302
    rx = row(app, "SELECT * FROM prescriptions")
    o = row(app, "SELECT * FROM orders")
    admin_id = row(app, "SELECT user_id FROM users WHERE role = 'ADMIN'")[0]
    assert rx["status"] == "APPROVED" and rx["reviewed_by"] == admin_id and rx["reviewed_at"]
    assert o["status"] == "CONFIRMED"
    hist = row(app, "SELECT * FROM order_status_history ORDER BY history_id DESC")
    assert hist["status"] == "CONFIRMED" and hist["changed_by"] == admin_id
    assert any("confirmed" in m.subject.lower() and m.to == "cust@example.com" for m in outbox)


def test_reject_requires_reason(app, setup):
    place_rx_order(app, setup)
    order = row(app, "SELECT * FROM orders")
    r = post_form(admin_client(app), f"/admin/prescriptions/{order['order_id']}/reject", {"reason": "  "},
                  get_url="/admin/prescriptions")
    assert r.status_code == 400 and "reason" in r.get_data(as_text=True).lower()
    assert row(app, "SELECT status FROM prescriptions")[0] == "PENDING"


def test_reject_cancels_restores_stock_and_refunds(app, setup, outbox):
    place_rx_order(app, setup, card=True)
    assert row(app, "SELECT quantity_in_stock FROM inventory WHERE product_id = ?", setup["amox"])[0] == 28
    order = row(app, "SELECT * FROM orders")
    r = post_form(admin_client(app), f"/admin/prescriptions/{order['order_id']}/reject",
                  {"reason": "Prescription is older than 30 days"}, get_url="/admin/prescriptions")
    assert r.status_code == 302
    assert row(app, "SELECT status, review_note FROM prescriptions")[:] == ("REJECTED", "Prescription is older than 30 days")
    assert row(app, "SELECT status FROM orders")[0] == "CANCELLED"
    assert row(app, "SELECT quantity_in_stock FROM inventory WHERE product_id = ?", setup["amox"])[0] == 30
    assert row(app, "SELECT status FROM payments")[0] == "REFUNDED"
    ref = row(app, "SELECT transaction_ref FROM payments")[0]
    assert app.extensions["payment_gateway"].transactions[ref]["refunded"]
    mail = [m for m in outbox if m.to == "cust@example.com"][-1]
    assert "Prescription is older than 30 days" in mail.body


def test_second_decision_refused(app, setup):
    place_rx_order(app, setup)
    order = row(app, "SELECT * FROM orders")
    a = admin_client(app)
    post_form(a, f"/admin/prescriptions/{order['order_id']}/approve", {}, get_url="/admin/prescriptions")
    r = post_form(a, f"/admin/prescriptions/{order['order_id']}/reject", {"reason": "late"}, get_url="/admin/prescriptions")
    assert r.status_code == 409
    assert row(app, "SELECT status FROM orders")[0] == "CONFIRMED"


def test_awaiting_rx_order_cannot_be_confirmed_or_shipped_by_status_change(app, setup):
    place_rx_order(app, setup)
    order = row(app, "SELECT * FROM orders")
    a = admin_client(app)
    for target in ("CONFIRMED", "SHIPPED"):
        r = post_form(a, f"/admin/orders/{order['order_id']}/status", {"status": target},
                      get_url=f"/admin/orders/{order['order_id']}")
        assert r.status_code == 409
    assert row(app, "SELECT status FROM orders")[0] == "AWAITING_RX"


def test_customer_sees_prescription_status_and_reason(app, setup):
    owner, _ = place_rx_order(app, setup)
    order = row(app, "SELECT * FROM orders")
    post_form(admin_client(app), f"/admin/prescriptions/{order['order_id']}/reject", {"reason": "Unreadable scan"},
              get_url="/admin/prescriptions")
    html = owner.get(f"/orders/{order['order_id']}").get_data(as_text=True)
    assert "Rejected" in html and "Unreadable scan" in html
