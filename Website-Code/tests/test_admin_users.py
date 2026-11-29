"""Task 10 — admin user management (FR-015..FR-017) and settings (FR-082, NFR-030). TC-13, TC-14."""
import pytest

from omsw.db import get_db
from tests.conftest import login, make_address, make_category, make_product, make_user, post_form


@pytest.fixture
def admin(app):
    make_user(app, email="admin@example.com", role="ADMIN", name="Head Pharmacist")
    c = app.test_client()
    login(c, email="admin@example.com")
    return c


@pytest.fixture
def people(app):
    mona = make_user(app, email="mona@example.com", name="Mona Adel")
    karim = make_user(app, email="karim@example.com", name="Karim Samir")
    return {"mona": mona, "karim": karim}


def place_order(app, email):
    pid = make_product(app, make_category(app, f"Cat {email}"), stock=20)
    uid = get_uid(app, email)
    aid = make_address(app, uid)
    c = app.test_client()
    login(c, email=email)
    post_form(c, f"/cart/add/{pid}", {"quantity": "1"}, get_url=f"/product/{pid}")
    r = post_form(c, "/checkout", {"address_id": str(aid), "payment_method": "CASH_ON_DELIVERY"})
    assert r.status_code == 302


def get_uid(app, email):
    with app.app_context():
        return get_db().execute("SELECT user_id FROM users WHERE email = ?", (email,)).fetchone()[0]


def test_user_list_shows_required_columns(app, admin, people):
    place_order(app, "mona@example.com")
    html = admin.get("/admin/users").get_data(as_text=True)
    for part in ("Mona Adel", "mona@example.com", "01000000000", "Karim Samir", "Active"):
        assert part in html
    assert 'data-orders="1"' in html and 'data-orders="0"' in html
    assert "Head Pharmacist" not in html                                   # customers only


@pytest.mark.parametrize("term", ["mona", "MONA@EXAMPLE", "0100000"])
def test_user_search(app, admin, people, term):
    html = admin.get("/admin/users", query_string={"q": term}).get_data(as_text=True)
    assert "Mona Adel" in html
    if term != "0100000":
        assert "Karim Samir" not in html


def test_user_details_with_order_history(app, admin, people):
    place_order(app, "mona@example.com")
    html = admin.get(f"/admin/users/{people['mona']}").get_data(as_text=True)
    with app.app_context():
        number = get_db().execute("SELECT order_number FROM orders").fetchone()[0]
    assert "Mona Adel" in html and number in html and "12 Tahrir St" in html


def test_deactivate_blocks_login_and_ends_session_then_reactivate(app, admin, people):
    mona = app.test_client()
    login(mona, email="mona@example.com")
    assert mona.get("/cart").status_code == 200
    r = post_form(admin, f"/admin/users/{people['mona']}/active", {"active": "0"}, get_url="/admin/users")
    assert r.status_code == 302
    assert mona.get("/cart").status_code == 302                            # session ended at once
    r = login(app.test_client(), email="mona@example.com")
    assert r.status_code == 401 and "deactivated" in r.get_data(as_text=True)
    post_form(admin, f"/admin/users/{people['mona']}/active", {"active": "1"}, get_url="/admin/users")
    assert login(app.test_client(), email="mona@example.com").status_code == 302
    with app.app_context():
        actions = [r[0] for r in get_db().execute("SELECT action FROM audit_logs WHERE entity_type = 'USER'")]
    assert actions == ["DEACTIVATE", "ACTIVATE"]


def test_admin_cannot_deactivate_admin_accounts(app, admin):
    uid = get_uid(app, "admin@example.com")
    r = post_form(admin, f"/admin/users/{uid}/active", {"active": "0"}, get_url="/admin/users")
    assert r.status_code == 404


def test_customer_cannot_open_user_admin(app, people):
    c = app.test_client()
    login(c, email="mona@example.com")
    assert c.get("/admin/users").status_code == 403
    assert c.get(f"/admin/users/{people['karim']}").status_code == 403


def test_settings_page_updates_values(app, admin):
    r = post_form(admin, "/admin/settings", {"delivery_fee": "25", "free_delivery_threshold": "400",
                                            "default_reorder_level": "12", "max_qty_per_product": "8"})
    assert r.status_code == 302
    with app.app_context():
        vals = dict(get_db().execute("SELECT setting_key, setting_value FROM settings").fetchall())
    assert vals == {"delivery_fee": "25", "free_delivery_threshold": "400", "default_reorder_level": "12",
                    "max_qty_per_product": "8"}


@pytest.mark.parametrize("key, value", [("delivery_fee", "-1"), ("max_qty_per_product", "0"),
                                        ("free_delivery_threshold", "abc"), ("default_reorder_level", "1.5")])
def test_settings_validation(app, admin, key, value):
    data = {"delivery_fee": "30", "free_delivery_threshold": "500", "default_reorder_level": "10",
            "max_qty_per_product": "10", key: value}
    r = post_form(admin, "/admin/settings", data)
    assert r.status_code == 400 and f'id="{key}-error"' in r.get_data(as_text=True)
    with app.app_context():
        assert get_db().execute("SELECT setting_value FROM settings WHERE setting_key = 'delivery_fee'").fetchone()[0] == "30"


def test_max_units_setting_cannot_exceed_ten(app, admin):
    """Code review PR #1: BR-4 caps a cart line at 10 (schema CHECK); a higher setting made add-to-cart fail with 500."""
    r = post_form(admin, "/admin/settings", {"delivery_fee": "30", "free_delivery_threshold": "500",
                                            "default_reorder_level": "10", "max_qty_per_product": "20"})
    assert r.status_code == 400 and 'id="max_qty_per_product-error"' in r.get_data(as_text=True)
