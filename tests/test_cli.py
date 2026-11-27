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
