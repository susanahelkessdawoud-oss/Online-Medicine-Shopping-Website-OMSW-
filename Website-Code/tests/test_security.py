"""Task 2 — password hashing, password policy, CSRF, role guard, idle timeout (FR-010, FR-013, NFR-012..015, NFR-018)."""
from datetime import datetime, timedelta

import pytest
from flask import Blueprint

from omsw.security import hash_password, verify_password, password_problems, login_required, role_required
from tests.conftest import make_user, login, csrf_from


@pytest.fixture
def guarded_app(app):
    bp = Blueprint("probe", __name__)

    @bp.route("/probe/customer")
    @login_required
    def customer_page():
        return "customer ok"

    @bp.route("/probe/admin")
    @role_required("ADMIN")
    def admin_page():
        return "admin ok"

    app.register_blueprint(bp)
    return app


def test_password_hash_is_salted():
    a, b = hash_password("Passw0rd!"), hash_password("Passw0rd!")
    assert a != b
    assert "Passw0rd!" not in a and "Passw0rd!" not in b
    assert verify_password(a, "Passw0rd!") and not verify_password(a, "wrong")


@pytest.mark.parametrize("pw, ok", [("Passw0rd", True), ("short1", False), ("allletters", False), ("12345678", False)])
def test_password_policy(pw, ok):
    assert (password_problems(pw) == []) is ok


def test_post_without_csrf_is_rejected(client):
    r = client.post("/login", data={"email": "x@example.com", "password": "Passw0rd!"})
    assert r.status_code == 400


def test_login_page_has_csrf_token(client):
    assert csrf_from(client.get("/login").get_data(as_text=True))


def test_guest_redirected_from_customer_page(guarded_app):
    r = guarded_app.test_client().get("/probe/customer")
    assert r.status_code == 302 and "/login" in r.headers["Location"]


def test_customer_gets_403_on_admin_page(guarded_app):
    client = guarded_app.test_client()
    make_user(guarded_app)
    login(client)
    assert client.get("/probe/customer").status_code == 200
    assert client.get("/probe/admin").status_code == 403


def test_admin_reaches_admin_page(guarded_app):
    client = guarded_app.test_client()
    make_user(guarded_app, email="admin@example.com", role="ADMIN")
    login(client, email="admin@example.com")
    assert client.get("/probe/admin").status_code == 200


def test_session_expires_after_30_minutes_idle(guarded_app):
    client = guarded_app.test_client()
    make_user(guarded_app)
    start = datetime(2026, 11, 28, 10, 0, 0)
    guarded_app.config["NOW"] = lambda: start
    login(client)
    guarded_app.config["NOW"] = lambda: start + timedelta(minutes=29)
    assert client.get("/probe/customer").status_code == 200
    guarded_app.config["NOW"] = lambda: start + timedelta(minutes=29 + 31)
    r = client.get("/probe/customer")
    assert r.status_code == 302 and "/login" in r.headers["Location"]


def test_logout_ends_session(guarded_app):
    client = guarded_app.test_client()
    make_user(guarded_app)
    login(client)
    from tests.conftest import post_form
    post_form(client, "/logout", {}, get_url="/account")
    assert client.get("/probe/customer").status_code == 302


@pytest.mark.parametrize("target", ["/%09/evil.example/x", "//evil.example", "/\\evil.example", "https://evil.example/",
                                    "/%0d%0a/evil.example", "/ /evil.example"])
def test_login_next_cannot_redirect_off_site(app, client, target):
    """Code review PR #1: a tab/newline after the first slash turned ?next= into an open redirect."""
    make_user(app)
    from tests.conftest import post_form
    r = post_form(client, f"/login?next={target}", {"email": "cust@example.com", "password": "Passw0rd!"}, get_url="/login")
    location = r.headers["Location"]
    assert "evil.example" not in location and location == "/"


def test_login_next_keeps_same_site_path(app, client):
    make_user(app)
    from tests.conftest import post_form
    r = post_form(client, "/login?next=/product/3%3Fx%3D1", {"email": "cust@example.com", "password": "Passw0rd!"},
                  get_url="/login")
    assert r.headers["Location"] == "/product/3?x=1"
