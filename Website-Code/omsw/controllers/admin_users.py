"""Admin: customer accounts and business settings (UC-12). ADMIN only (NFR-012)."""
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from ..security import role_required
from ..services.users_admin import SETTINGS, UserAdminService
from ..services.validation import ValidationError

bp = Blueprint("admin_users", __name__, url_prefix="/admin")


@bp.route("/users")
@role_required("ADMIN")
def users():
    q = request.args.get("q", "").strip()
    return render_template("admin/users/list.html", users=UserAdminService().list(q), q=q)


@bp.route("/users/<int:user_id>")
@role_required("ADMIN")
def user_detail(user_id):
    d = UserAdminService().details(user_id)
    if d is None:
        abort(404)
    return render_template("admin/users/detail.html", **d)


@bp.route("/users/<int:user_id>/active", methods=["POST"])
@role_required("ADMIN")
def set_active(user_id):
    active = request.form.get("active") == "1"
    try:
        UserAdminService().set_active(user_id, active, g.user["user_id"])
    except LookupError:
        abort(404)
    flash("Account activated." if active else "Account deactivated. The customer can no longer log in.", "success")
    return redirect(request.form.get("back") if request.form.get("back", "").startswith("/admin/users")
                    else url_for("admin_users.users"))


@bp.route("/settings", methods=["GET", "POST"])
@role_required("ADMIN")
def settings():
    svc = UserAdminService()
    errors, form = {}, None
    if request.method == "POST":
        try:
            svc.update_settings(request.form, g.user["user_id"])
        except ValidationError as exc:
            errors, form = exc.errors, request.form
        else:
            flash("Settings saved. New values apply to carts and new orders immediately.", "success")
            return redirect(url_for("admin_users.settings"))
    current = {r["setting_key"]: r["setting_value"] for r in svc.settings()}
    return render_template("admin/settings.html", spec=SETTINGS, values=form or current, errors=errors), \
        (400 if errors else 200)
