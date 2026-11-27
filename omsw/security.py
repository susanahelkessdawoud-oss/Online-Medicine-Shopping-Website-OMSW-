"""Password hashing, CSRF protection, session idle timeout and role-based access.
FR-010, FR-013, FR-014, NFR-009, NFR-010, NFR-012, NFR-014, NFR-015.

Password hashing uses Werkzeug's scrypt (salted, memory-hard). SRS NFR-009 names bcrypt; the bcrypt package
cannot be installed in this environment, and scrypt is a salted adaptive hash of at least equal strength.
Recorded as a deviation in docs/verification/REQUIREMENTS_CHECKLIST.md.
"""
import hmac
import re
import secrets
from datetime import timedelta
from functools import wraps

from flask import abort, current_app, g, redirect, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from . import clock
from .db import get_db

PASSWORD_MIN = 8


def hash_password(password: str) -> str:
    return generate_password_hash(password, method="scrypt")


def verify_password(password_hash: str, password: str) -> bool:
    return check_password_hash(password_hash, password)


def password_problems(password: str) -> list[str]:
    """TBD-01 resolution: at least 8 characters with at least one letter and one digit."""
    problems = []
    if len(password or "") < PASSWORD_MIN:
        problems.append(f"Password must be at least {PASSWORD_MIN} characters.")
    if not re.search(r"[A-Za-z]", password or ""):
        problems.append("Password must contain a letter.")
    if not re.search(r"\d", password or ""):
        problems.append("Password must contain a digit.")
    return problems


def hash_token(raw: str) -> str:
    """Tokens are stored hashed (SHA-256) so a database leak does not expose live links."""
    import hashlib
    return hashlib.sha256(raw.encode()).hexdigest()


def new_token() -> str:
    return secrets.token_urlsafe(32)


# ---- CSRF -------------------------------------------------------------------------------------
def csrf_token() -> str:
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


def _check_csrf():
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        sent = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token", "")
        expected = session.get("csrf", "")
        if not expected or not hmac.compare_digest(sent, expected):
            abort(400, description="The form expired or was not sent from this site. Reload the page and try again.")


# ---- Session ----------------------------------------------------------------------------------
def log_in(user_row):
    csrf = session.get("csrf")
    session.clear()                      # new session on log-in (prevents fixation)
    session["user_id"] = user_row["user_id"]
    session["role"] = user_row["role"]
    session["last_seen"] = clock.iso(clock.now())
    session["csrf"] = csrf or secrets.token_urlsafe(32)
    session.permanent = False


def log_out():
    session.clear()


def _load_user():
    g.user = None
    uid = session.get("user_id")
    if uid is None:
        return
    last = clock.parse(session.get("last_seen"))
    idle = timedelta(minutes=current_app.config["SESSION_IDLE_MINUTES"])
    now = clock.now()
    if last is None or now - last > idle:
        session.clear()
        g.session_expired = True
        return
    row = get_db().execute("SELECT * FROM users WHERE user_id = ?", (uid,)).fetchone()
    if row is None or not row["is_active"]:
        session.clear()                  # deactivated accounts lose their session at once (FR-017)
        return
    g.user = row
    session["last_seen"] = clock.iso(now)


def current_user():
    return g.get("user")


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.get("user") is None:
            return redirect(url_for("auth.login", next=request.full_path if request.method == "GET" else None,
                                    expired=1 if g.get("session_expired") else None))
        return view(*args, **kwargs)
    return wrapped


def role_required(role):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if g.get("user") is None:
                return redirect(url_for("auth.login", next=request.full_path if request.method == "GET" else None))
            if g.user["role"] != role:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator


def init_app(app):
    app.before_request(_load_user)
    app.before_request(_check_csrf)
    app.jinja_env.globals["csrf_token"] = csrf_token
    app.jinja_env.globals["current_user"] = current_user

    @app.after_request
    def security_headers(resp):
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "same-origin")
        resp.headers.setdefault("Content-Security-Policy",
                                "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; frame-ancestors 'none'")
        return resp
