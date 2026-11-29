"""Task 5 — admin products, categories, audit log (FR-064..FR-068, FR-074, NFR-007, NFR-012, NFR-033). TC-45..TC-48."""
import io
import json
from datetime import date, timedelta

import pytest

from omsw.db import get_db
from tests.conftest import login, make_category, make_product, make_user, post_form

NEXT_YEAR = (date.today() + timedelta(days=365)).isoformat()
PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
       b"\x00\x00\x00\rIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82")


@pytest.fixture
def admin(app, client):
    uid = make_user(app, email="admin@example.com", role="ADMIN")
    login(client, email="admin@example.com")
    return uid


def form(cat_id, **over):
    data = {"name": "Ibuprofen 400 mg", "category_id": str(cat_id), "manufacturer": "Kahira",
            "description": "Pain and fever relief", "price": "38.50", "dosage_form": "Tablet",
            "initial_stock": "40", "reorder_level": "8", "expiry_date": NEXT_YEAR}
    data.update(over)
    return data


def q(app, sql, *args):
    with app.app_context():
        return get_db().execute(sql, args).fetchall()


def test_admin_pages_need_admin_role(app, client):
    make_user(app)
    login(client)
    for url in ("/admin", "/admin/products", "/admin/products/new", "/admin/categories"):
        assert client.get(url).status_code == 403
    assert app.test_client().get("/admin/products").status_code == 302


def test_dashboard(app, client, admin):
    r = client.get("/admin")
    assert r.status_code == 200 and "Dashboard" in r.get_data(as_text=True)


def test_create_product_with_inventory_and_audit(app, client, admin):
    cat = make_category(app)
    r = post_form(client, "/admin/products/new", {**form(cat), "requires_prescription": "1",
                                                  "image": (io.BytesIO(PNG), "pill.png")},
                  content_type="multipart/form-data")
    assert r.status_code == 302
    p = q(app, "SELECT p.*, i.quantity_in_stock, i.reorder_level, i.expiry_date FROM products p "
               "JOIN inventory i USING(product_id) WHERE name = 'Ibuprofen 400 mg'")[0]
    assert (p["price"], p["quantity_in_stock"], p["reorder_level"], p["expiry_date"], p["requires_prescription"]) == \
           (38.5, 40, 8, NEXT_YEAR, 1)
    assert p["image_url"].startswith("/media/products/")
    assert client.get(p["image_url"]).status_code == 200
    log = q(app, "SELECT * FROM audit_logs WHERE entity_type = 'PRODUCT'")
    assert len(log) == 1 and log[0]["action"] == "CREATE" and log[0]["user_id"] == admin
    assert json.loads(log[0]["new_value"])["name"] == "Ibuprofen 400 mg"


def test_reorder_level_defaults_from_settings(app, client, admin):
    cat = make_category(app)
    html = client.get("/admin/products/new").get_data(as_text=True)
    assert 'name="reorder_level" value="10"' in html
    post_form(client, "/admin/products/new", form(cat, reorder_level=""))
    assert q(app, "SELECT reorder_level FROM inventory")[0][0] == 10


@pytest.mark.parametrize("field, value, message", [
    ("name", "", "Enter the product name"),
    ("price", "0", "greater than 0"),
    ("price", "abc", "greater than 0"),
    ("expiry_date", (date.today() - timedelta(days=1)).isoformat(), "in the future"),
    ("initial_stock", "-1", "0 or more"),
    ("reorder_level", "-2", "0 or more"),
    ("category_id", "999", "Choose a category"),
])
def test_invalid_product_is_not_saved(app, client, admin, field, value, message):
    cat = make_category(app)
    r = post_form(client, "/admin/products/new", form(cat, **{field: value}))
    html = r.get_data(as_text=True)
    assert r.status_code == 400 and message in html and f'id="{field}-error"' in html
    assert q(app, "SELECT COUNT(*) FROM products")[0][0] == 0
    assert q(app, "SELECT COUNT(*) FROM audit_logs")[0][0] == 0


def test_bad_image_rejected(app, client, admin):
    cat = make_category(app)
    r = post_form(client, "/admin/products/new", {**form(cat), "image": (io.BytesIO(b"MZ\x90 not an image"), "x.png")},
                  content_type="multipart/form-data")
    assert r.status_code == 400 and "JPG, PNG or WebP" in r.get_data(as_text=True)


def test_edit_product_audits_old_and_new_and_keeps_order_prices(app, client, admin):
    cat = make_category(app)
    pid = make_product(app, cat, price="45.00")
    cust = make_user(app, email="c@example.com")
    with app.app_context():
        db = get_db()
        oid = db.execute("INSERT INTO orders (order_number, user_id, payment_method, shipping_address, subtotal,"
                         " delivery_fee, total_amount) VALUES ('OMS-2026-000001', ?, 'CASH_ON_DELIVERY', 'x', 45, 30, 75)",
                         (cust,)).lastrowid
        db.execute("INSERT INTO order_items (order_id, product_id, quantity, unit_price) VALUES (?, ?, 1, 45)", (oid, pid))
    r = post_form(client, f"/admin/products/{pid}/edit",
                  form(cat, name="Paracetamol 500 mg", price="50.00", initial_stock="", expiry_date=NEXT_YEAR))
    assert r.status_code == 302
    assert q(app, "SELECT price FROM products WHERE product_id = ?", pid)[0][0] == 50.0
    assert q(app, "SELECT unit_price FROM order_items")[0][0] == 45.0                      # FR-034, FR-066
    log = q(app, "SELECT * FROM audit_logs WHERE action = 'UPDATE'")[0]
    assert json.loads(log["old_value"])["price"] == 45.0 and json.loads(log["new_value"])["price"] == 50.0


def test_soft_delete_hides_product_and_keeps_record(app, client, admin):
    cat = make_category(app)
    pid = make_product(app, cat)
    r = post_form(client, f"/admin/products/{pid}/delete", {}, get_url="/admin/products")
    assert r.status_code == 302
    assert q(app, "SELECT is_active FROM products WHERE product_id = ?", pid)[0][0] == 0
    assert app.test_client().get(f"/product/{pid}").status_code == 404
    assert q(app, "SELECT action FROM audit_logs")[-1][0] == "DELETE"
    assert "Paracetamol 500 mg" in client.get("/admin/products").get_data(as_text=True)   # still listed for admin


def test_categories_add_rename_and_protected_delete(app, client, admin):
    post_form(client, "/admin/categories", {"name": "Skin Care", "description": ""})
    r = post_form(client, "/admin/categories", {"name": "skin care", "description": ""})
    assert r.status_code == 400 and "already exists" in r.get_data(as_text=True)
    cid = q(app, "SELECT category_id FROM categories WHERE name = 'Skin Care'")[0][0]
    post_form(client, f"/admin/categories/{cid}", {"name": "Skin & Hair", "description": "Creams"},
              get_url="/admin/categories")
    assert q(app, "SELECT name FROM categories WHERE category_id = ?", cid)[0][0] == "Skin & Hair"
    make_product(app, cid)
    r = post_form(client, f"/admin/categories/{cid}/delete", {}, get_url="/admin/categories")
    assert r.status_code == 400 and "contains products" in r.get_data(as_text=True)
    empty = make_category(app, "Empty")
    post_form(client, f"/admin/categories/{empty}/delete", {}, get_url="/admin/categories")
    assert q(app, "SELECT COUNT(*) FROM categories WHERE category_id = ?", empty)[0][0] == 0
    actions = [r[0] for r in q(app, "SELECT action FROM audit_logs WHERE entity_type = 'CATEGORY' ORDER BY log_id")]
    assert actions == ["CREATE", "UPDATE", "DELETE"]
