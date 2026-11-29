import re
from datetime import date, timedelta

import pytest

from omsw import create_app
from omsw.config import TestConfig
from omsw.db import get_db


@pytest.fixture
def app(tmp_path):
    class Cfg(TestConfig):
        DATABASE = str(tmp_path / "test.sqlite3")
        UPLOAD_FOLDER = str(tmp_path / "uploads")
        PRODUCT_IMAGE_FOLDER = str(tmp_path / "product_images")
    app = create_app(Cfg)
    with app.app_context():
        from omsw.db import init_db
        init_db()
    yield app


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def db(app):
    with app.app_context():
        yield get_db()


@pytest.fixture
def outbox(app):
    return app.extensions["notifier"].messages


def csrf_from(html: str) -> str:
    m = re.search(r'name="csrf_token" value="([^"]+)"', html)
    assert m, "no CSRF token in page"
    return m.group(1)


def post_form(client, url, data, get_url=None, **kw):
    """GET the page to obtain the CSRF token, then POST the form."""
    page = client.get(get_url or url)
    data = dict(data)
    data["csrf_token"] = csrf_from(page.get_data(as_text=True))
    return client.post(url, data=data, **kw)


def make_user(app, email="cust@example.com", password="Passw0rd!", role="CUSTOMER", active=True, name="Test Customer"):
    from omsw.services.accounts import AccountService
    with app.app_context():
        svc = AccountService()
        uid = svc.create_user(name, email, "01000000000", password, role=role, active=active)
        return uid


def login(client, email="cust@example.com", password="Passw0rd!"):
    return post_form(client, "/login", {"email": email, "password": password})


def make_category(app, name="Pain Relief"):
    with app.app_context():
        db = get_db()
        cur = db.execute("INSERT INTO categories (name, description) VALUES (?, ?)", (name, ""))
        db.commit()
        return cur.lastrowid


def make_product(app, category_id, name="Paracetamol 500 mg", price="45.00", stock=50, rx=False,
                 expiry=None, reorder=10, active=True, manufacturer="Pharco"):
    with app.app_context():
        db = get_db()
        cur = db.execute(
            "INSERT INTO products (category_id, name, manufacturer, description, price, dosage_form, requires_prescription, image_url, is_active)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (category_id, name, manufacturer, "Test product", price, "Tablet", 1 if rx else 0, "", 1 if active else 0))
        pid = cur.lastrowid
        db.execute("INSERT INTO inventory (product_id, quantity_in_stock, reorder_level, expiry_date) VALUES (?, ?, ?, ?)",
                   (pid, stock, reorder, (expiry or (date.today() + timedelta(days=365))).isoformat()))
        db.commit()
        return pid


def make_address(app, user_id, street="12 Tahrir St", city="Cairo"):
    with app.app_context():
        db = get_db()
        cur = db.execute("INSERT INTO addresses (user_id, street, city, phone, is_default) VALUES (?, ?, ?, ?, 1)",
                         (user_id, street, city, "01000000000"))
        db.commit()
        return cur.lastrowid
