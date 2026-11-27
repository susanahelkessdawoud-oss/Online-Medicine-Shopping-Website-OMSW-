from flask import Blueprint, flash, redirect, render_template, request, url_for

from ..security import log_in, log_out
from ..services.accounts import AccountService, AccountUnavailable, InvalidCredentials

bp = Blueprint("auth", __name__)


def _safe_next(target):
    # Only same-site relative paths, so the log-in page cannot be used as an open redirect.
    if target and target.startswith("/") and not target.startswith("//"):
        return target
    return None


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
            default = "/admin" if user["role"] == "ADMIN" else "/"
            return redirect(_safe_next(request.args.get("next")) or default)
    expired = request.args.get("expired") == "1"
    return render_template("auth/login.html", error=error, email=email, expired=expired), (401 if error else 200)


@bp.route("/logout", methods=["POST"])
def logout():
    log_out()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))
