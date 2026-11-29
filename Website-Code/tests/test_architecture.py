"""Structural and cross-cutting rules: MVC (NFR-028), replaceable adapters (NFR-031), no secrets in logs (NFR-020),
backups (NFR-025)."""
import logging
import pathlib
import re
import sqlite3

from tests.conftest import post_form

PKG = pathlib.Path(__file__).resolve().parents[1] / "omsw"


def test_controllers_contain_no_sql():
    """NFR-028: controllers delegate to services; SQL lives in services and repositories only."""
    offenders = [p.name for p in (PKG / "controllers").glob("*.py")
                 if re.search(r"\.execute\(|SELECT |INSERT |UPDATE |DELETE FROM", p.read_text())]
    assert offenders == []


def test_templates_contain_no_business_rules():
    offenders = [str(p.relative_to(PKG)) for p in (PKG / "templates").rglob("*.html")
                 if re.search(r"get_db|execute\(|delivery_fee\s*=(?!=)|free_delivery_threshold", p.read_text())]
    assert offenders == []


def test_services_use_gateway_and_notifier_only_through_interfaces():
    """NFR-031 and CLAUDE.md: services never import concrete adapters (gateway, notifier, file stores)."""
    bad = []
    for p in (PKG / "services").glob("*.py"):
        text = p.read_text()
        if re.search(r"import smtplib|SimulatedGateway|SmtpNotifier|OutboxNotifier|PrescriptionStore|ProductImageStore",
                     text):
            bad.append(p.name)
    assert bad == []


def test_logs_contain_no_passwords_or_tokens(app, client, caplog):
    """NFR-020: registration and password reset log no password and no token."""
    caplog.set_level(logging.DEBUG)
    post_form(client, "/register", {"full_name": "Log Check", "email": "log@example.com", "phone": "01012345678",
                                    "password": "Secret123", "confirm_password": "Secret123"})
    post_form(client, "/forgot-password", {"email": "log@example.com"})
    tokens = [re.search(r"/(?:verify|reset)/([A-Za-z0-9_\-]+)", m.body).group(1)
              for m in app.extensions["notifier"].messages]
    assert len(tokens) == 2
    text = caplog.text
    assert "Secret123" not in text and not any(t in text for t in tokens)


def test_backup_command_creates_consistent_copy(app, tmp_path):
    target = tmp_path / "backup.sqlite3"
    result = app.test_cli_runner().invoke(args=["backup-db", str(target)])
    assert result.exit_code == 0, result.output
    with sqlite3.connect(target) as conn:
        assert conn.execute("SELECT COUNT(*) FROM settings").fetchone()[0] == 4
