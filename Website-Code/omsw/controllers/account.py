"""Customer profile and address book (UC-20; FR-005, FR-006; NFR-013, NFR-019)."""
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from ..repositories.users import UserRepository
from ..security import log_out, role_required
from ..services.accounts import AccountService
from ..services.order_queries import OrderQueries
from ..services.validation import ValidationError

bp = Blueprint("account", __name__, url_prefix="/account")


def _page(errors=None, status=200, form=None):
    uid = g.user["user_id"]
    return render_template("account/profile.html", user=g.user, addresses=UserRepository().addresses(uid),
                           summary=OrderQueries().customer_summary(uid), errors=errors or {}, form=form or {}), status


@bp.route("", methods=["GET", "POST"])
@role_required("CUSTOMER")
def profile():
    if request.method == "POST":
        try:
            AccountService().update_profile(g.user["user_id"], request.form.get("full_name"), request.form.get("phone"))
        except ValidationError as exc:
            return _page(exc.errors, 400, request.form)
        flash("Profile saved.", "success")
        return redirect(url_for("account.profile"))
    return _page()


@bp.route("/password", methods=["POST"])
@role_required("CUSTOMER")
def change_password():
    try:
        AccountService().change_password(g.user["user_id"], request.form.get("current_password"),
                                         request.form.get("password"), request.form.get("confirm_password"))
    except ValidationError as exc:
        return _page(exc.errors, 400)
    flash("Password changed.", "success")
    return redirect(url_for("account.profile"))


@bp.route("/addresses", methods=["POST"])
@role_required("CUSTOMER")
def add_address():
    try:
        AccountService().add_address(g.user["user_id"], request.form.get("street"), request.form.get("city"),
                                     request.form.get("phone"))
    except ValidationError as exc:
        return _page({f"new_{k}": v for k, v in exc.errors.items()}, 400, request.form)
    flash("Address added.", "success")
    return redirect(request.args.get("next") if request.args.get("next") == "/checkout" else url_for("account.profile"))


def _own_address(address_id):
    row = AccountService().get_address(g.user["user_id"], address_id)
    if row is None:
        abort(404)
    return row


@bp.route("/addresses/<int:address_id>", methods=["GET", "POST"])
@role_required("CUSTOMER")
def edit_address(address_id):
    address = _own_address(address_id)
    errors = {}
    if request.method == "POST":
        try:
            AccountService().update_address(g.user["user_id"], address_id, request.form.get("street"),
                                            request.form.get("city"), request.form.get("phone"))
        except ValidationError as exc:
            errors = exc.errors
            address = {**dict(address), **request.form}
        else:
            flash("Address saved.", "success")
            return redirect(url_for("account.profile"))
    return render_template("account/address_form.html", address=address, errors=errors), (400 if errors else 200)


@bp.route("/addresses/<int:address_id>/default", methods=["POST"])
@role_required("CUSTOMER")
def default_address(address_id):
    _own_address(address_id)
    AccountService().set_default_address(g.user["user_id"], address_id)
    flash("Default address changed.", "success")
    return redirect(url_for("account.profile"))


@bp.route("/addresses/<int:address_id>/delete", methods=["POST"])
@role_required("CUSTOMER")
def delete_address(address_id):
    _own_address(address_id)
    AccountService().delete_address(g.user["user_id"], address_id)
    flash("Address deleted.", "success")
    return redirect(url_for("account.profile"))


@bp.route("/remove", methods=["POST"])
@role_required("CUSTOMER")
def remove():
    try:
        AccountService().remove_account(g.user["user_id"], request.form.get("password"))
    except ValidationError as exc:
        return _page(exc.errors, 400)
    log_out()
    flash("Your personal data was removed. Order records are kept for the legal retention period.", "info")
    return redirect(url_for("auth.login"))
