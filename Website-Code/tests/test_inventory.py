"""Task 6 — inventory, restocking, low-stock alerts via Observer (FR-069..FR-072, FR-074, FR-080, NFR-027). TC-49, TC-50, TC-60."""
import threading

import pytest

from omsw.db import get_db, transaction
from omsw.services.inventory import InsufficientStock, InventoryService
from tests.conftest import login, make_category, make_product, make_user, post_form


@pytest.fixture
def admin(app, client):
    uid = make_user(app, email="admin@example.com", role="ADMIN")
    login(client, email="admin@example.com")
    return uid


def stock(app, pid):
    with app.app_context():
        return get_db().execute("SELECT quantity_in_stock FROM inventory WHERE product_id = ?", (pid,)).fetchone()[0]


def alerts(app, pid):
    with app.app_context():
        return get_db().execute("SELECT * FROM stock_alerts WHERE product_id = ? ORDER BY alert_id", (pid,)).fetchall()


def test_reduce_to_reorder_level_creates_one_alert_and_one_email(app, outbox):
    pid = make_product(app, make_category(app), stock=12, reorder=10)
    with app.app_context():
        with transaction():
            InventoryService().reduce_stock([(pid, 2)], user_id=None)       # 10 -> at reorder level
        with transaction():
            InventoryService().reduce_stock([(pid, 1)], user_id=None)       # 9 -> still low, no second alert
    rows = alerts(app, pid)
    assert len(rows) == 1 and rows[0]["qty_at_alert"] == 10 and rows[0]["is_resolved"] == 0
    admin_mails = [m for m in outbox if m.to == app.config["ADMIN_EMAIL"]]
    assert len(admin_mails) == 1 and "Paracetamol 500 mg" in admin_mails[0].body


def test_reduce_below_zero_raises_and_changes_nothing(app, outbox):
    cat = make_category(app)
    a = make_product(app, cat, "A", stock=5)
    b = make_product(app, cat, "B", stock=1)
    with app.app_context():
        with pytest.raises(InsufficientStock) as exc:
            with transaction():
                InventoryService().reduce_stock([(a, 2), (b, 3)], user_id=None)
    assert exc.value.product_id == b and exc.value.available == 1
    assert stock(app, a) == 5 and stock(app, b) == 1
    assert alerts(app, a) == [] and outbox == []                     # no e-mail for a rolled-back change


def test_restore_stock_resolves_alert_when_above_reorder(app):
    pid = make_product(app, make_category(app), stock=11, reorder=10)
    with app.app_context():
        with transaction():
            InventoryService().reduce_stock([(pid, 3)], user_id=None)
        with transaction():
            InventoryService().restore_stock([(pid, 3)], user_id=None)
    assert stock(app, pid) == 11 and alerts(app, pid)[0]["is_resolved"] == 1


def test_stock_changes_are_audited(app):
    pid = make_product(app, make_category(app), stock=20)
    with app.app_context():
        with transaction():
            InventoryService().reduce_stock([(pid, 4)], user_id=None)
        rows = get_db().execute("SELECT * FROM audit_logs WHERE entity_type = 'INVENTORY'").fetchall()
    assert len(rows) == 1 and '"quantity_in_stock": 20' in rows[0]["old_value"] and '"quantity_in_stock": 16' in rows[0]["new_value"]


@pytest.mark.parametrize("qty", ["0", "-5", "abc", ""])
def test_restock_requires_positive_quantity(app, client, admin, qty):
    pid = make_product(app, make_category(app), stock=3)
    r = post_form(client, f"/admin/inventory/{pid}/restock", {"quantity": qty}, get_url="/admin/inventory")
    assert r.status_code == 400 and "positive whole number" in r.get_data(as_text=True)
    assert stock(app, pid) == 3


def test_restock_adds_stock_and_resolves_alert_only_above_reorder(app, client, admin):
    pid = make_product(app, make_category(app), stock=12, reorder=10)
    with app.app_context():
        with transaction():
            InventoryService().reduce_stock([(pid, 10)], user_id=None)       # 2 left, alert open
    post_form(client, f"/admin/inventory/{pid}/restock", {"quantity": "8"}, get_url="/admin/inventory")
    assert stock(app, pid) == 10 and alerts(app, pid)[0]["is_resolved"] == 0   # 10 is not above 10
    post_form(client, f"/admin/inventory/{pid}/restock", {"quantity": "1"}, get_url="/admin/inventory")
    assert stock(app, pid) == 11 and alerts(app, pid)[0]["is_resolved"] == 1
    with app.app_context():
        actions = [r[0] for r in get_db().execute("SELECT action FROM audit_logs WHERE entity_type = 'INVENTORY'")]
    assert actions.count("RESTOCK") == 2


def test_new_product_at_or_below_reorder_level_raises_alert(app, client, admin):
    from datetime import date, timedelta
    cat = make_category(app)
    post_form(client, "/admin/products/new", {"name": "Low one", "category_id": str(cat), "price": "10",
                                              "initial_stock": "3", "reorder_level": "5",
                                              "expiry_date": (date.today() + timedelta(days=90)).isoformat()})
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM stock_alerts WHERE is_resolved = 0").fetchone()[0] == 1


def test_inventory_list_highlights_low_rows_and_shows_alerts(app, client, admin):
    cat = make_category(app)
    low = make_product(app, cat, "Low product", stock=11, reorder=10)
    make_product(app, cat, "Plenty product", stock=100)
    with app.app_context():
        with transaction():
            InventoryService().reduce_stock([(low, 6)], user_id=None)
    html = client.get("/admin/inventory").get_data(as_text=True)
    assert "Low product" in html and "Plenty product" in html
    assert html.count('class="row-low"') == 1 and "Alert open" in html


def test_customer_cannot_restock(app, client):
    pid = make_product(app, make_category(app), stock=3)
    make_user(app)
    login(client)
    r = post_form(client, f"/admin/inventory/{pid}/restock", {"quantity": "5"}, get_url="/account")
    assert r.status_code == 403 and stock(app, pid) == 3


def test_concurrent_reductions_never_go_negative(app):
    """NFR-027: 8 threads each try to take 1 of 5 units; exactly 5 succeed."""
    pid = make_product(app, make_category(app), stock=5, reorder=0)
    results = []

    def worker():
        with app.app_context():
            try:
                with transaction():
                    InventoryService().reduce_stock([(pid, 1)], user_id=None)
                results.append("ok")
            except InsufficientStock:
                results.append("short")

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert results.count("ok") == 5 and results.count("short") == 3 and stock(app, pid) == 0
