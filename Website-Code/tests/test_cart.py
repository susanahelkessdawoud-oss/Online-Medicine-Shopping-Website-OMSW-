"""Task 7a — cart and billing (FR-026..FR-034, FR-082, BR-3, BR-4, BR-8). TC-20..TC-26."""
from datetime import date, timedelta
from decimal import Decimal

import pytest

from omsw.db import get_db
from omsw.domain import bill
from tests.conftest import login, make_category, make_product, make_user, post_form


@pytest.fixture
def shop(app):
    cat = make_category(app)
    return {
        "amox": make_product(app, cat, "Amoxicillin 500 mg", "120.00", stock=30, rx=True),
        "para": make_product(app, cat, "Paracetamol 500 mg", "45.00", stock=50),
        "few": make_product(app, cat, "Rare Syrup", "60.00", stock=3),
        "big": make_product(app, cat, "Glucometer", "500.00", stock=20),
    }


@pytest.fixture
def customer(app, client):
    uid = make_user(app)
    login(client)
    return uid


def add(client, pid, qty=1):
    return post_form(client, f"/cart/add/{pid}", {"quantity": str(qty)}, get_url=f"/product/{pid}")


def lines(app, uid):
    with app.app_context():
        return {r["product_id"]: r["quantity"] for r in get_db().execute(
            "SELECT ci.* FROM cart_items ci JOIN carts c USING(cart_id) WHERE c.user_id = ?", (uid,))}


# ---- pure billing rules -----------------------------------------------------------------------
def test_bill_example_from_srs():
    b = bill([(Decimal("120.00"), 2), (Decimal("45.00"), 1)], Decimal("30"), Decimal("500"))
    assert (b.subtotal, b.delivery_fee, b.total) == (Decimal("285.00"), Decimal("30.00"), Decimal("315.00"))


def test_free_delivery_from_threshold():
    b = bill([(Decimal("500.00"), 1)], Decimal("30"), Decimal("500"))
    assert (b.delivery_fee, b.total) == (Decimal("0.00"), Decimal("500.00"))
    assert bill([(Decimal("499.99"), 1)], Decimal("30"), Decimal("500")).delivery_fee == Decimal("30.00")


def test_empty_bill_has_no_delivery_fee():
    assert bill([], Decimal("30"), Decimal("500")).total == Decimal("0.00")


# ---- cart behaviour ---------------------------------------------------------------------------
def test_guest_add_to_cart_goes_to_login_and_back(app, client, shop):
    make_user(app)
    r = add(client, shop["para"])
    assert r.status_code == 302 and "/login" in r.headers["Location"] and f"/product/{shop['para']}" in r.headers["Location"]
    r = post_form(client, r.headers["Location"], {"email": "cust@example.com", "password": "Passw0rd!"})
    assert r.headers["Location"] == f"/product/{shop['para']}"


def test_add_and_merge_lines(app, client, shop, customer):
    add(client, shop["para"], 2)
    add(client, shop["para"], 3)
    add(client, shop["amox"], 1)
    assert lines(app, customer) == {shop["para"]: 5, shop["amox"]: 1}


def test_quantity_above_stock_refused_with_available_quantity(app, client, shop, customer):
    r = add(client, shop["few"], 4)
    assert r.status_code == 400 and "You can order at most 3" in r.get_data(as_text=True)
    assert lines(app, customer) == {}


def test_quantity_above_ten_refused(app, client, shop, customer):
    add(client, shop["para"], 8)
    r = add(client, shop["para"], 3)
    assert r.status_code == 400 and "You can order at most 10" in r.get_data(as_text=True)
    assert lines(app, customer) == {shop["para"]: 8}


@pytest.mark.parametrize("qty", ["0", "-1", "abc"])
def test_invalid_quantity_refused(app, client, shop, customer, qty):
    assert add(client, shop["para"], qty).status_code == 400


def test_cannot_add_hidden_or_expired_product(app, client, customer):
    cat = make_category(app, "Other")
    old = make_product(app, cat, "Old", expiry=date.today() - timedelta(days=1))
    assert add_raw(client, old).status_code == 404


def add_raw(client, pid):
    return post_form(client, f"/cart/add/{pid}", {"quantity": "1"}, get_url="/cart")


def test_update_and_remove_lines(app, client, shop, customer):
    add(client, shop["para"], 2)
    add(client, shop["amox"], 1)
    post_form(client, f"/cart/update/{shop['para']}", {"quantity": "4"}, get_url="/cart")
    post_form(client, f"/cart/remove/{shop['amox']}", {}, get_url="/cart")
    assert lines(app, customer) == {shop["para"]: 4}
    r = post_form(client, f"/cart/update/{shop['para']}", {"quantity": "11"}, get_url="/cart")
    assert r.status_code == 400 and lines(app, customer) == {shop["para"]: 4}


def test_cart_page_shows_bill(app, client, shop, customer):
    add(client, shop["amox"], 2)
    add(client, shop["para"], 1)
    html = client.get("/cart").get_data(as_text=True)
    for part in ("240.00 EGP", "285.00 EGP", "30.00 EGP", "315.00 EGP", "badge-rx"):
        assert part in html


def test_empty_cart_message(app, client, customer):
    html = client.get("/cart").get_data(as_text=True)
    assert "Your cart is empty" in html and "Continue shopping" in html


def test_cart_persists_between_sessions(app, client, shop, customer):
    add(client, shop["para"], 2)
    other = app.test_client()
    login(other)
    assert "Paracetamol 500 mg" in other.get("/cart").get_data(as_text=True)


def test_delivery_settings_are_read_from_database(app, client, shop, customer):
    with app.app_context():
        db = get_db()
        db.execute("UPDATE settings SET setting_value = '25' WHERE setting_key = 'delivery_fee'")
        db.execute("UPDATE settings SET setting_value = '200' WHERE setting_key = 'free_delivery_threshold'")
    add(client, shop["para"], 1)
    assert "25.00 EGP" in client.get("/cart").get_data(as_text=True)
    add(client, shop["para"], 4)                                         # 225 >= 200 -> free
    assert "Free" in client.get("/cart").get_data(as_text=True)


def test_cart_uses_current_price(app, client, shop, customer):
    add(client, shop["para"], 2)
    with app.app_context():
        get_db().execute("UPDATE products SET price = 50 WHERE product_id = ?", (shop["para"],))
    assert "100.00 EGP" in client.get("/cart").get_data(as_text=True)


def test_admin_has_no_cart(app, client, shop):
    make_user(app, email="admin@example.com", role="ADMIN")
    login(client, email="admin@example.com")
    assert client.get("/cart").status_code == 403
