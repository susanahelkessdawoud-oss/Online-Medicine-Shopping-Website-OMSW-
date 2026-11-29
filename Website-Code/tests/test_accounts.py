"""Task 3 — accounts (FR-001..FR-014, FR-075..FR-077, NFR-010, NFR-013, NFR-015, NFR-019, NFR-026). TC-01..TC-12, TC-62."""
import re
from datetime import datetime, timedelta

import pytest

from omsw.db import get_db
from omsw.security import hash_token
from tests.conftest import login, make_address, make_user, post_form

REG = {"full_name": "Mona Adel", "email": "mona@example.com", "phone": "01012345678",
       "password": "Secure123", "confirm_password": "Secure123"}


def link_in(message, path):
    m = re.search(rf"https?://[^\s]+{path}/([A-Za-z0-9_\-]+)", message.body)
    assert m, message.body
    return m.group(1)


def user_row(app, email):
    with app.app_context():
        return get_db().execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()


def freeze(app, when):
    app.config["NOW"] = lambda: when


# ---- registration (TC-01..TC-03) --------------------------------------------------------------
def test_register_creates_inactive_user_with_cart_and_sends_verification(app, client, outbox):
    r = post_form(client, "/register", REG)
    assert r.status_code == 302
    u = user_row(app, "mona@example.com")
    assert u["is_active"] == 0 and u["role"] == "CUSTOMER" and u["password_hash"] != "Secure123"
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM carts WHERE user_id = ?", (u["user_id"],)).fetchone()[0] == 1
    assert len(outbox) == 1 and outbox[0].to == "mona@example.com"
    token = link_in(outbox[0], "/verify")
    with app.app_context():
        row = get_db().execute("SELECT * FROM auth_tokens WHERE user_id = ?", (u["user_id"],)).fetchone()
    assert row["token_type"] == "EMAIL_VERIFICATION" and row["token_hash"] == hash_token(token) != token


def test_duplicate_email_refused(app, client):
    make_user(app, email="mona@example.com")
    r = post_form(client, "/register", {**REG, "email": "MONA@example.com"})
    assert r.status_code == 400 and "already registered" in r.get_data(as_text=True)


@pytest.mark.parametrize("field, value, message", [
    ("full_name", "", "Enter your full name"),
    ("email", "not-an-email", "Enter a valid e-mail address"),
    ("phone", "12ab", "Enter a valid phone number"),
    ("password", "short", "at least 8 characters"),
    ("confirm_password", "Different1", "Passwords do not match"),
])
def test_invalid_registration_shows_field_error(app, client, field, value, message):
    r = post_form(client, "/register", {**REG, field: value})
    html = r.get_data(as_text=True)
    assert r.status_code == 400 and message in html
    assert f'id="{field}-error"' in html            # error rendered next to its field (NFR-022)
    assert user_row(app, "mona@example.com") is None


# ---- verification (TC-04) ---------------------------------------------------------------------
def test_verification_link_activates_once(app, client, outbox):
    post_form(client, "/register", REG)
    token = link_in(outbox[0], "/verify")
    assert client.get(f"/verify/{token}").status_code == 200
    assert user_row(app, "mona@example.com")["is_active"] == 1
    r = client.get(f"/verify/{token}")
    assert r.status_code == 400


def test_expired_verification_link_refused_and_resend_works(app, client, outbox):
    start = datetime(2026, 11, 28, 9, 0)
    freeze(app, start)
    post_form(client, "/register", REG)
    token = link_in(outbox[0], "/verify")
    freeze(app, start + timedelta(hours=24, minutes=1))
    r = client.get(f"/verify/{token}")
    assert r.status_code == 400 and "expired" in r.get_data(as_text=True)
    assert user_row(app, "mona@example.com")["is_active"] == 0
    post_form(client, "/verify/resend", {"email": "mona@example.com"}, get_url="/verify/resend")
    assert len(outbox) == 2
    assert client.get(f"/verify/{link_in(outbox[1], '/verify')}").status_code == 200
    assert user_row(app, "mona@example.com")["is_active"] == 1


# ---- log-in (TC-07, TC-08) --------------------------------------------------------------------
def test_customer_login_opens_storefront_and_admin_login_opens_dashboard(app, client):
    make_user(app)
    make_user(app, email="admin@example.com", role="ADMIN")
    assert login(client).headers["Location"] == "/"
    client2 = app.test_client()
    assert login(client2, email="admin@example.com").headers["Location"] == "/admin"


def test_wrong_password_gives_generic_message(app, client):
    make_user(app)
    r = login(client, password="Wrong1234")
    assert r.status_code == 401 and "e-mail or password is incorrect" in r.get_data(as_text=True)
    r = login(client, email="nobody@example.com")
    assert r.status_code == 401 and "e-mail or password is incorrect" in r.get_data(as_text=True)


def test_unverified_and_deactivated_accounts_refused(app, client):
    make_user(app, email="new@example.com", active=False)
    r = login(client, email="new@example.com")
    assert r.status_code == 401 and "not active" in r.get_data(as_text=True)


# ---- lock-out (TC-10) -------------------------------------------------------------------------
def test_five_failures_lock_for_15_minutes(app, client, outbox):
    make_user(app)
    start = datetime(2026, 11, 28, 12, 0)
    freeze(app, start)
    for _ in range(5):
        login(client, password="Wrong1234")
    assert any("locked" in m.subject.lower() for m in outbox)          # FR-077
    r = login(client)                                                   # correct password while locked
    assert r.status_code == 401 and "locked" in r.get_data(as_text=True)
    freeze(app, start + timedelta(minutes=15, seconds=1))
    assert login(client).status_code == 302
    assert user_row(app, "cust@example.com")["failed_login_count"] == 0


def test_success_resets_failure_counter(app, client):
    make_user(app)
    for _ in range(4):
        login(client, password="Wrong1234")
    assert login(client).status_code == 302
    assert user_row(app, "cust@example.com")["failed_login_count"] == 0


# ---- password reset (TC-11) -------------------------------------------------------------------
def test_reset_link_works_once(app, client, outbox):
    make_user(app)
    post_form(client, "/forgot-password", {"email": "cust@example.com"})
    token = link_in(outbox[-1], "/reset")
    r = post_form(client, f"/reset/{token}", {"password": "NewPass99", "confirm_password": "NewPass99"})
    assert r.status_code == 302
    assert login(app.test_client(), password="NewPass99").status_code == 302
    r = client.get(f"/reset/{token}")
    assert r.status_code == 400


def test_reset_link_expires_after_30_minutes(app, client, outbox):
    make_user(app)
    start = datetime(2026, 11, 28, 8, 0)
    freeze(app, start)
    post_form(client, "/forgot-password", {"email": "cust@example.com"})
    token = link_in(outbox[-1], "/reset")
    freeze(app, start + timedelta(minutes=31))
    assert client.get(f"/reset/{token}").status_code == 400


def test_reset_request_for_unknown_email_reveals_nothing(app, client, outbox):
    r = post_form(client, "/forgot-password", {"email": "ghost@example.com"})
    assert r.status_code == 302 and outbox == []


def test_reset_enforces_password_policy(app, client, outbox):
    make_user(app)
    post_form(client, "/forgot-password", {"email": "cust@example.com"})
    token = link_in(outbox[-1], "/reset")
    r = post_form(client, f"/reset/{token}", {"password": "weak", "confirm_password": "weak"})
    assert r.status_code == 400


# ---- profile and password change (TC-05) ------------------------------------------------------
def test_profile_update(app, client):
    make_user(app)
    login(client)
    r = post_form(client, "/account", {"full_name": "Updated Name", "phone": "01199999999"})
    assert r.status_code == 302
    u = user_row(app, "cust@example.com")
    assert u["full_name"] == "Updated Name" and u["phone"] == "01199999999"


def test_password_change_requires_current_password(app, client):
    make_user(app)
    login(client)
    r = post_form(client, "/account/password",
                  {"current_password": "Wrong1234", "password": "NewPass99", "confirm_password": "NewPass99"},
                  get_url="/account")
    assert r.status_code == 400
    r = post_form(client, "/account/password",
                  {"current_password": "Passw0rd!", "password": "NewPass99", "confirm_password": "NewPass99"},
                  get_url="/account")
    assert r.status_code == 302
    assert login(app.test_client(), password="NewPass99").status_code == 302


# ---- addresses (TC-06, NFR-013) ---------------------------------------------------------------
def test_address_add_edit_default_delete(app, client):
    uid = make_user(app)
    login(client)
    post_form(client, "/account/addresses", {"street": "1 Nile St", "city": "Giza", "phone": "01011111111"}, get_url="/account")
    post_form(client, "/account/addresses", {"street": "2 Corniche", "city": "Alexandria", "phone": "01022222222"}, get_url="/account")
    with app.app_context():
        rows = get_db().execute("SELECT * FROM addresses WHERE user_id = ? ORDER BY address_id", (uid,)).fetchall()
    assert [r["is_default"] for r in rows] == [1, 0]          # first address becomes the default
    a1, a2 = rows[0]["address_id"], rows[1]["address_id"]
    post_form(client, f"/account/addresses/{a2}/default", {}, get_url="/account")
    post_form(client, f"/account/addresses/{a1}", {"street": "1 Nile Street", "city": "Giza", "phone": ""},
              get_url=f"/account/addresses/{a1}")
    with app.app_context():
        rows = {r["address_id"]: r for r in get_db().execute("SELECT * FROM addresses WHERE user_id = ?", (uid,))}
    assert rows[a2]["is_default"] == 1 and rows[a1]["is_default"] == 0 and rows[a1]["street"] == "1 Nile Street"
    post_form(client, f"/account/addresses/{a2}/delete", {}, get_url="/account")
    with app.app_context():
        rows = get_db().execute("SELECT * FROM addresses WHERE user_id = ?", (uid,)).fetchall()
    assert len(rows) == 1 and rows[0]["is_default"] == 1      # remaining address becomes default


def test_customer_cannot_touch_another_customers_address(app, client):
    make_user(app)
    other = make_user(app, email="other@example.com")
    aid = make_address(app, other)
    login(client)
    assert client.get(f"/account/addresses/{aid}").status_code == 404
    r = post_form(client, f"/account/addresses/{aid}/delete", {}, get_url="/account")
    assert r.status_code == 404
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM addresses WHERE address_id = ?", (aid,)).fetchone()[0] == 1


# ---- logout, removal, e-mail failure ----------------------------------------------------------
def test_account_removal_anonymises_personal_data(app, client):
    uid = make_user(app)
    make_address(app, uid)
    login(client)
    r = post_form(client, "/account/remove", {"password": "Passw0rd!"}, get_url="/account")
    assert r.status_code == 302
    with app.app_context():
        u = get_db().execute("SELECT * FROM users WHERE user_id = ?", (uid,)).fetchone()
        n_addr = get_db().execute("SELECT COUNT(*) FROM addresses WHERE user_id = ?", (uid,)).fetchone()[0]
    assert u["email"] != "cust@example.com" and u["full_name"] == "Removed customer" and u["phone"] is None
    assert u["is_active"] == 0 and n_addr == 0
    assert login(app.test_client()).status_code == 401


class FailingNotifier:
    messages = []

    def send(self, to, subject, body):
        return False


def test_email_failure_does_not_roll_back_registration(app, client):
    app.extensions["notifier"] = FailingNotifier()
    r = post_form(client, "/register", REG)
    assert r.status_code == 302
    assert user_row(app, "mona@example.com") is not None


def test_parallel_failed_logins_still_lock_the_account(app):
    """Code review PR #1: the failure counter was read-then-written, so parallel guesses only counted once."""
    import threading
    make_user(app)
    clients = [app.test_client() for _ in range(12)]
    tokens = [re.search(r'name="csrf_token" value="([^"]+)"', c.get("/login").get_data(as_text=True)).group(1)
              for c in clients]
    barrier = threading.Barrier(len(clients))

    def attempt(c, t):
        barrier.wait()
        c.post("/login", data={"email": "cust@example.com", "password": "Wrong9999", "csrf_token": t})

    threads = [threading.Thread(target=attempt, args=pair) for pair in zip(clients, tokens)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert user_row(app, "cust@example.com")["locked_until"] is not None
