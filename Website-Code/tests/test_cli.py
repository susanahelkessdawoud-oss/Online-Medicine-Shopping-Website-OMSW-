"""CLI: init-db and create-admin (plan Task 1 interfaces)."""
from omsw.db import get_db


def test_init_db_command(app):
    result = app.test_cli_runner().invoke(args=["init-db"])
    assert result.exit_code == 0 and "initialised" in result.output


def test_create_admin_creates_active_admin(app):
    result = app.test_cli_runner().invoke(
        args=["create-admin", "--name", "Head Pharmacist", "--email", "pharma@example.com"],
        input="Admin1234\nAdmin1234\n")
    assert result.exit_code == 0, result.output
    with app.app_context():
        u = get_db().execute("SELECT * FROM users WHERE email = 'pharma@example.com'").fetchone()
    assert u["role"] == "ADMIN" and u["is_active"] == 1 and u["password_hash"] != "Admin1234"


def test_create_admin_enforces_password_policy(app):
    result = app.test_cli_runner().invoke(
        args=["create-admin", "--name", "X", "--email", "pharma@example.com"], input="weak\nweak\n")
    assert result.exit_code != 0
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0


def _count(app, table):
    with app.app_context():
        return get_db().execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def test_seed_demo_fills_an_empty_catalogue_through_the_admin_service(app, client):
    """Demo catalogue for a first run, modelled on an Egyptian pharmacy: at least 25 products in at least 8
    categories, every product with a description, stock, price and expiry; prescription-only products,
    one product at its reorder level (opens a low-stock alert) and one out of stock. No accounts are created."""
    result = app.test_cli_runner().invoke(args=["seed-demo"])
    assert result.exit_code == 0, result.output
    with app.app_context():
        db = get_db()
        products = db.execute("SELECT p.*, i.quantity_in_stock, i.reorder_level, i.expiry_date FROM products p"
                              " JOIN inventory i USING (product_id)").fetchall()
        assert len(products) >= 25 and db.execute("SELECT COUNT(*) FROM categories").fetchone()[0] >= 8
        assert all(p["description"] and p["manufacturer"] for p in products)
        assert any(p["requires_prescription"] for p in products)
        assert any(0 < p["quantity_in_stock"] <= p["reorder_level"] for p in products)
        assert any(p["quantity_in_stock"] == 0 for p in products)
        assert db.execute("SELECT COUNT(*) FROM stock_alerts WHERE is_resolved = 0").fetchone()[0] >= 1
        assert db.execute("SELECT COUNT(*) FROM audit_logs WHERE action = 'CREATE' AND entity_type = 'PRODUCT'"
                          ).fetchone()[0] == len(products)
        assert db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0     # no accounts or passwords seeded
    assert b"Panadol" in client.get("/search?q=panadol").data


def test_seed_demo_refuses_a_catalogue_that_already_has_products(app):
    runner = app.test_cli_runner()
    assert runner.invoke(args=["seed-demo"]).exit_code == 0
    before = _count(app, "products")
    again = runner.invoke(args=["seed-demo"])
    assert again.exit_code != 0 and "already" in again.output
    assert _count(app, "products") == before
