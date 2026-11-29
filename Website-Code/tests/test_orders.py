"""Task 9 — order tracking, cancellation, admin processing, invoice (FR-035, FR-046, FR-047, FR-057..FR-063, FR-079,
BR-2, NFR-007, NFR-013). TC-27, TC-34, TC-35, TC-41..TC-44, TC-55."""
from datetime import datetime, timedelta, timezone

import pytest

from omsw.db import get_db
from tests.conftest import login, make_address, make_category, make_product, make_user, post_form

APPROVE = "4242424242424242"


@pytest.fixture
def shop(app):
    cat = make_category(app)
    return {"para": make_product(app, cat, "Paracetamol 500 mg", "45.00", stock=50),
            "vitc": make_product(app, cat, "Vitamin C 1000 mg", "85.00", stock=40)}


@pytest.fixture
def cust(app):
    uid = make_user(app)
    aid = make_address(app, uid)
    c = app.test_client()
    login(c)
    return {"id": uid, "addr": aid, "client": c}


@pytest.fixture
def admin(app):
    make_user(app, email="admin@example.com", role="ADMIN")
    c = app.test_client()
    login(c, email="admin@example.com")
    return c


def place(cust, pid, qty=1, card=False):
    c = cust["client"]
    post_form(c, f"/cart/add/{pid}", {"quantity": str(qty)}, get_url=f"/product/{pid}")
    data = {"address_id": str(cust["addr"]), "payment_method": "CARD" if card else "CASH_ON_DELIVERY"}
    if card:
        data.update({"card_name": "T C", "card_number": APPROVE, "card_expiry": "12/30", "card_cvc": "123"})
    r = post_form(c, "/checkout", data)
    assert r.status_code == 302, r.get_data(as_text=True)
    return int(r.headers["Location"].rsplit("/", 1)[1])


def q(app, sql, *args):
    with app.app_context():
        return get_db().execute(sql, args).fetchall()


def set_status(admin, oid, status, note=""):
    return post_form(admin, f"/admin/orders/{oid}/status", {"status": status, "note": note}, get_url=f"/admin/orders/{oid}")


# ---- customer side ----------------------------------------------------------------------------
def test_my_orders_empty_state(app, cust):
    html = cust["client"].get("/orders").get_data(as_text=True)
    assert "You have not placed any orders yet" in html and "Start shopping" in html


def test_my_orders_newest_first_with_badges(app, cust, shop):
    first = place(cust, shop["para"])
    second = place(cust, shop["vitc"])
    html = cust["client"].get("/orders").get_data(as_text=True)
    n1, n2 = (q(app, "SELECT order_number FROM orders WHERE order_id = ?", i)[0][0] for i in (first, second))
    assert html.index(n2) < html.index(n1) and "status--pending" in html


def test_order_details_with_timeline(app, cust, shop, admin):
    oid = place(cust, shop["para"], 2)
    set_status(admin, oid, "CONFIRMED")
    html = cust["client"].get(f"/orders/{oid}").get_data(as_text=True)
    for part in ("Paracetamol 500 mg", "90.00 EGP", "120.00 EGP", "Cash on delivery", "12 Tahrir St", "Pending", "Confirmed"):
        assert part in html


def test_other_customers_order_is_hidden(app, cust, shop):
    oid = place(cust, shop["para"])
    make_user(app, email="other@example.com")
    other = app.test_client()
    login(other, email="other@example.com")
    for url in (f"/orders/{oid}", f"/orders/{oid}/invoice"):
        assert other.get(url).status_code == 404
    assert post_form(other, f"/orders/{oid}/cancel", {}, get_url="/orders").status_code == 404


@pytest.mark.parametrize("card", [False, True])
def test_cancel_restores_stock_and_refunds(app, cust, shop, card, outbox):
    oid = place(cust, shop["para"], 3, card=card)
    r = post_form(cust["client"], f"/orders/{oid}/cancel", {"reason": "Ordered by mistake"}, get_url=f"/orders/{oid}")
    assert r.status_code == 302
    assert q(app, "SELECT status FROM orders")[0][0] == "CANCELLED"
    assert q(app, "SELECT quantity_in_stock FROM inventory WHERE product_id = ?", shop["para"])[0][0] == 50
    pays = q(app, "SELECT status FROM payments")
    assert [p[0] for p in pays] == (["REFUNDED"] if card else [])
    hist = q(app, "SELECT status, changed_by, note FROM order_status_history ORDER BY history_id")[-1]
    assert hist[0] == "CANCELLED" and hist[1] == cust["id"] and hist[2] == "Ordered by mistake"
    assert any("cancelled" in m.subject.lower() for m in outbox)


def test_cancel_refused_after_shipping(app, cust, shop, admin):
    oid = place(cust, shop["para"])
    set_status(admin, oid, "CONFIRMED")
    set_status(admin, oid, "SHIPPED")
    r = post_form(cust["client"], f"/orders/{oid}/cancel", {}, get_url=f"/orders/{oid}")
    assert r.status_code == 409 and q(app, "SELECT status FROM orders")[0][0] == "SHIPPED"
    assert "Cancel order" not in cust["client"].get(f"/orders/{oid}").get_data(as_text=True)


def test_invoice_shows_frozen_prices(app, cust, shop):
    oid = place(cust, shop["para"], 2)
    with app.app_context():
        get_db().execute("UPDATE products SET price = 99 WHERE product_id = ?", (shop["para"],))
    html = cust["client"].get(f"/orders/{oid}/invoice").get_data(as_text=True)
    number = q(app, "SELECT order_number FROM orders")[0][0]
    for part in (number, "Test Customer", "12 Tahrir St", "45.00 EGP", "90.00 EGP", "30.00 EGP", "120.00 EGP", "Cash on delivery"):
        assert part in html
    assert "99.00" not in html


# ---- admin side -------------------------------------------------------------------------------
def test_admin_transitions_only_forward_one_step(app, cust, shop, admin, outbox):
    oid = place(cust, shop["para"])
    assert set_status(admin, oid, "SHIPPED").status_code == 409            # skip refused
    assert set_status(admin, oid, "CONFIRMED", "Checked").status_code == 302
    assert set_status(admin, oid, "PENDING").status_code == 409            # backward refused
    assert set_status(admin, oid, "SHIPPED").status_code == 302
    assert set_status(admin, oid, "DELIVERED").status_code == 302
    assert set_status(admin, oid, "CANCELLED").status_code == 409
    hist = q(app, "SELECT status, changed_by, changed_at FROM order_status_history ORDER BY history_id")
    assert [h[0] for h in hist] == ["PENDING", "CONFIRMED", "SHIPPED", "DELIVERED"]
    admin_id = q(app, "SELECT user_id FROM users WHERE role = 'ADMIN'")[0][0]
    assert all(h[1] == admin_id and h[2] for h in hist[1:])
    subjects = [m.subject for m in outbox if m.to == "cust@example.com"]
    assert sum("is now" in s for s in subjects) == 3                       # FR-079


def test_delivered_cash_order_records_payment(app, cust, shop, admin):
    oid = place(cust, shop["para"])
    for s in ("CONFIRMED", "SHIPPED", "DELIVERED"):
        set_status(admin, oid, s)
    pay = q(app, "SELECT * FROM payments")
    assert len(pay) == 1 and (pay[0]["method"], pay[0]["status"], pay[0]["amount"]) == ("CASH_ON_DELIVERY", "PAID", 75.0)


def test_admin_cancel_with_reason(app, cust, shop, admin):
    oid = place(cust, shop["para"], 2, card=True)
    r = post_form(admin, f"/admin/orders/{oid}/cancel", {"reason": ""}, get_url=f"/admin/orders/{oid}")
    assert r.status_code == 400
    r = post_form(admin, f"/admin/orders/{oid}/cancel", {"reason": "Customer called to cancel"}, get_url=f"/admin/orders/{oid}")
    assert r.status_code == 302
    assert q(app, "SELECT status FROM orders")[0][0] == "CANCELLED"
    assert q(app, "SELECT status FROM payments")[0][0] == "REFUNDED"


def test_admin_order_list_filters(app, cust, shop, admin):
    a = place(cust, shop["para"])
    b = place(cust, shop["vitc"])
    set_status(admin, b, "CONFIRMED")
    na, nb = (q(app, "SELECT order_number FROM orders WHERE order_id = ?", i)[0][0] for i in (a, b))
    html = admin.get("/admin/orders").get_data(as_text=True)
    assert html.index(nb) < html.index(na)                                  # newest first
    html = admin.get("/admin/orders?status=CONFIRMED").get_data(as_text=True)
    assert nb in html and na not in html
    html = admin.get("/admin/orders?customer=cust@example").get_data(as_text=True)
    assert na in html and nb in html
    html = admin.get("/admin/orders?customer=nobody").get_data(as_text=True)
    assert na not in html
    today = datetime.now(timezone.utc).date()
    html = admin.get(f"/admin/orders?from={today - timedelta(days=1)}&to={today + timedelta(days=1)}").get_data(as_text=True)
    assert na in html
    html = admin.get(f"/admin/orders?from={today + timedelta(days=2)}").get_data(as_text=True)
    assert na not in html


def test_admin_order_details(app, cust, shop, admin):
    oid = place(cust, shop["para"], 2)
    html = admin.get(f"/admin/orders/{oid}").get_data(as_text=True)
    for part in ("Test Customer", "cust@example.com", "12 Tahrir St", "01000000000", "Paracetamol 500 mg", "120.00 EGP",
                 "Cash on delivery", "Pending"):
        assert part in html
    assert 'value="CONFIRMED"' in html                                      # only the next status is offered


def test_customer_cannot_use_admin_order_endpoints(app, cust, shop):
    oid = place(cust, shop["para"])
    assert cust["client"].get("/admin/orders").status_code == 403
    r = post_form(cust["client"], f"/admin/orders/{oid}/status", {"status": "CONFIRMED"}, get_url="/orders")
    assert r.status_code == 403
    assert q(app, "SELECT status FROM orders")[0][0] == "PENDING"


def test_my_account_dashboard_shows_order_counts_and_recent_orders(app, cust, shop, admin):
    """Customer dashboard on My account: total and open orders, and the three most recent orders."""
    ids = [place(cust, shop["para"]) for _ in range(4)]
    set_status(admin, ids[0], "CONFIRMED")
    set_status(admin, ids[0], "SHIPPED")
    set_status(admin, ids[0], "DELIVERED")
    html = cust["client"].get("/account").get_data(as_text=True)
    numbers = [q(app, "SELECT order_number FROM orders WHERE order_id = ?", i)[0][0] for i in ids]
    assert 'data-stat="orders-total">4<' in html and 'data-stat="orders-open">3<' in html
    for n in numbers[1:]:
        assert n in html
    assert numbers[0] not in html                                        # only the three most recent
