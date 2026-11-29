import sqlite3

import pytest

ERD_TABLES = {
    "users", "auth_tokens", "addresses", "audit_logs", "carts", "cart_items", "orders", "order_status_history",
    "categories", "products", "order_items", "payments", "inventory", "stock_alerts", "prescriptions", "settings",
}


def test_all_erd_tables_exist(db):
    names = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert ERD_TABLES <= names


def test_product_price_must_be_positive(db):
    db.execute("INSERT INTO categories (name) VALUES ('Vitamins')")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO products (category_id, name, price) VALUES (1, 'X', 0)")


def test_stock_cannot_go_negative(db):
    db.execute("INSERT INTO categories (name) VALUES ('Vitamins')")
    db.execute("INSERT INTO products (category_id, name, price) VALUES (1, 'X', 10)")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO inventory (product_id, quantity_in_stock, reorder_level) VALUES (1, -1, 10)")


def test_foreign_keys_enforced(db):
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO products (category_id, name, price) VALUES (999, 'X', 10)")


def test_default_settings(db):
    rows = dict(db.execute("SELECT setting_key, setting_value FROM settings").fetchall())
    assert rows["delivery_fee"] == "30"
    assert rows["free_delivery_threshold"] == "500"
    assert rows["default_reorder_level"] == "10"
    assert rows["max_qty_per_product"] == "10"
