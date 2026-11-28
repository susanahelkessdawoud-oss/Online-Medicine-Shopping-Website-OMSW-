"""Authentication controller: register, verify, log in/out, password reset (UC-01, UC-02, UC-19)."""
from flask import Blueprint, flash, redirect, render_template, request, url_for

from ..security import current_user, log_in, log_out
from ..services.accounts import AccountService, AccountUnavailable, InvalidCredentials, TokenError
from ..services.validation import ValidationError

bp = Blueprint("auth", __name__)


def home_for(user):
    """FR-009: storefront after customer log-in, dashboard after admin log-in."""
    return "/admin" if user["role"] == "ADMIN" else "/"


def _safe_next(target):
    """Only a same-site path may follow log-in, so the page cannot be used as an open redirect.
    Browsers drop tabs/newlines and treat a backslash like a slash, so any of those (or a host part) is refused."""
    from urllib.parse import urlsplit
    if not target or not target.startswith("/") or any(c.isspace() or ord(c) < 32 or c == "\\" for c in target):
        return None
    parts = urlsplit(target)
    if parts.scheme or parts.netloc or target.startswith("//"):
        return None
    return target


@bp.route("/register", methods=["GET", "POST"])
def register():
    errors, form = {}, {}
    if request.method == "POST":
        form = request.form
        try:
            AccountService().register(form.get("full_name"), form.get("email"), form.get("phone"),
                                      form.get("password"), form.get("confirm_password"))
        except ValidationError as exc:
            errors = exc.errors
        else:
            flash("Account created. We sent a verification link to your e-mail address; open it to activate "
                  "your account.", "success")
            return redirect(url_for("auth.login"))
    return render_template("auth/register.html", errors=errors, form=form), (400 if errors else 200)


@bp.route("/verify/<token>")
def verify(token):
    try:
        AccountService().verify_email(token)
    except TokenError as exc:
        return render_template("auth/verify_result.html", ok=False, message=str(exc)), 400
    return render_template("auth/verify_result.html", ok=True)


@bp.route("/verify/resend", methods=["GET", "POST"])
def resend_verification():
    if request.method == "POST":
        AccountService().resend_verification(request.form.get("email", ""))
        flash("If that address belongs to an account that is waiting for verification, a new link is on its way.",
              "info")
        return redirect(url_for("auth.login"))
    return render_template("auth/resend.html")


@bp.route("/login", methods=["GET", "POST"])
def login():
    error = None
    email = ""
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        try:
            user = AccountService().authenticate(email, request.form.get("password", ""))
        except InvalidCredentials:
            error = "The e-mail or password is incorrect."
        except AccountUnavailable as exc:
            error = str(exc)
        else:
            log_in(user)
            return redirect(_safe_next(request.args.get("next")) or home_for(user))
    elif current_user() is not None:
        return redirect(home_for(current_user()))
    expired = request.args.get("expired") == "1"
    return render_template("auth/login.html", error=error, email=email, expired=expired), (401 if error else 200)


@bp.route("/logout", methods=["POST"])
def logout():
    log_out()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))


@bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        AccountService().request_password_reset(request.form.get("email", ""))
        flash("If an account exists for that address, we sent a password-reset link. It is valid for 30 minutes.",
              "info")
        return redirect(url_for("auth.login"))
    return render_template("auth/forgot.html")


@bp.route("/reset/<token>", methods=["GET", "POST"])
def reset_password(token):
    svc = AccountService()
    try:
        svc.check_reset_token(token)
    except TokenError as exc:
        return render_template("auth/verify_result.html", ok=False, message=str(exc), reset=True), 400
    errors = {}
    if request.method == "POST":
        try:
            svc.reset_password(token, request.form.get("password"), request.form.get("confirm_password"))
        except ValidationError as exc:
            errors = exc.errors
        else:
            flash("Your password was changed. Log in with the new password.", "success")
            return redirect(url_for("auth.login"))
    return render_template("auth/reset.html", errors=errors, token=token), (400 if errors else 200)
