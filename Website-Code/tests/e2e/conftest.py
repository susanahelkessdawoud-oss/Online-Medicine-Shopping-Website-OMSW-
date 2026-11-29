"""Browser journeys against a real server (Task 11). Run: pytest tests/e2e  (skipped when no Chrome is found).

Set OMSW_CHROME to the Chrome/Chromium executable if it is not on PATH as google-chrome or chromium.
"""
import os
import shutil
import socket
import threading
from datetime import date, timedelta

import pytest
from werkzeug.serving import make_server

from omsw import create_app
from omsw.config import TestConfig
from omsw.db import get_db, init_db

CHROME = os.environ.get("OMSW_CHROME") or shutil.which("google-chrome") or shutil.which("chromium")


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def live(tmp_path_factory):
    if not CHROME:
        pytest.skip("No Chrome/Chromium executable found (set OMSW_CHROME)")
    tmp = tmp_path_factory.mktemp("e2e")
    port = _free_port()

    class Cfg(TestConfig):
        DATABASE = str(tmp / "e2e.sqlite3")
        UPLOAD_FOLDER = str(tmp / "rx")
        PRODUCT_IMAGE_FOLDER = str(tmp / "img")
        BASE_URL = f"http://127.0.0.1:{port}"
        TESTING = False

    app = create_app(Cfg)
    with app.app_context():
        init_db()
        from omsw.services.accounts import AccountService
        AccountService().create_user("Head Pharmacist", "admin@example.com", "01000000001", "Admin1234",
                                     role="ADMIN", active=True)
        db = get_db()
        cat = db.execute("INSERT INTO categories (name, description) VALUES ('Pain Relief', 'Tablets and syrups')").lastrowid
        db.execute("INSERT INTO categories (name, description) VALUES ('Vitamins', NULL)")
        exp = (date.today() + timedelta(days=365)).isoformat()
        for name, price, stock, rx in (("Paracetamol 500 mg", "45.00", 50, 0), ("Amoxicillin 500 mg", "120.00", 30, 1),
                                       ("Ibuprofen 400 mg", "38.50", 12, 0)):
            pid = db.execute("INSERT INTO products (category_id, name, manufacturer, description, price, dosage_form,"
                             " requires_prescription) VALUES (?, ?, 'Test Pharma', 'Test product', ?, 'Tablet', ?)",
                             (cat, name, price, rx)).lastrowid
            db.execute("INSERT INTO inventory (product_id, quantity_in_stock, reorder_level, expiry_date) VALUES (?, ?, 10, ?)",
                       (pid, stock, exp))
    server = make_server("127.0.0.1", port, app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield {"url": f"http://127.0.0.1:{port}", "app": app, "tmp": tmp}
    server.shutdown()


@pytest.fixture(scope="module")
def browser(live):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, headless=True, args=["--no-sandbox"])
        yield b
        b.close()


@pytest.fixture
def page(browser, live):
    ctx = browser.new_context(base_url=live["url"], viewport={"width": 1280, "height": 900})
    pg = ctx.new_page()
    pg.on("dialog", lambda d: d.accept())               # confirm() dialogs for destructive actions
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    # Console errors (CSP violations, script errors). "Failed to load resource" is reported for every 4xx page,
    # including the 400 answers to deliberately invalid forms, so failing sub-resources are checked separately.
    pg.on("console", lambda m: errors.append(m.text)
          if m.type == "error" and not m.text.startswith("Failed to load resource") else None)
    pg.on("response", lambda r: errors.append(f"{r.status} {r.url}")
          if r.status >= 400 and r.request.resource_type != "document" else None)
    yield pg
    ctx.close()
    assert errors == [], errors                          # no JS errors, CSP violations or broken assets
