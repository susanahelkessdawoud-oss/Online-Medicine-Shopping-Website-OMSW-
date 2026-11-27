"""Customer orders: list, details, invoice, cancellation, prescription file (UC-08, UC-09, UC-16; NFR-013, NFR-016)."""
from flask import Blueprint, Response, abort, flash, g, redirect, render_template, request, url_for

from ..adapters.file_storage import StorageError
from ..security import login_required, role_required
from ..services.lifecycle import InvalidTransition, OrderLifecycle
from ..services.order_queries import OrderQueries
from ..services.prescriptions import store

bp = Blueprint("orders", __name__)


@bp.route("/orders")
@role_required("CUSTOMER")
def my_orders():
    return render_template("orders/list.html", orders=OrderQueries().for_customer(g.user["user_id"]))


def _own(order_id):
    d = OrderQueries().detail(order_id, user_id=g.user["user_id"])
    if d is None:
        abort(404)                         # also for other customers' orders: do not reveal that it exists
    return d


@bp.route("/orders/<int:order_id>")
@role_required("CUSTOMER")
def order_detail(order_id):
    return render_template("orders/detail.html", **_own(order_id), error=None)


@bp.route("/orders/<int:order_id>/invoice")
@login_required
def invoice(order_id):
    uid = None if g.user["role"] == "ADMIN" else g.user["user_id"]
    d = OrderQueries().detail(order_id, user_id=uid)
    if d is None:
        abort(404)
    return render_template("orders/invoice.html", **d)


@bp.route("/orders/<int:order_id>/cancel", methods=["POST"])
@role_required("CUSTOMER")
def cancel(order_id):
    _own(order_id)
    try:
        OrderLifecycle().customer_cancel(order_id, g.user["user_id"], request.form.get("reason"))
    except LookupError:
        abort(404)
    except InvalidTransition as exc:
        return render_template("orders/detail.html", **_own(order_id), error=str(exc)), 409
    flash("Your order was cancelled. Any card payment is refunded to the same card.", "success")
    return redirect(url_for("orders.order_detail", order_id=order_id))


@bp.route("/prescriptions/<int:prescription_id>/file")
@login_required
def prescription_file(prescription_id):
    rx = OrderQueries().prescription(prescription_id)
    if rx is None or (g.user["role"] != "ADMIN" and rx["user_id"] != g.user["user_id"]):
        abort(404)
    try:
        data = store().load(rx["file_url"])
    except StorageError:
        abort(404)
    resp = Response(data, mimetype=rx["content_type"] or "application/octet-stream")
    resp.headers["Cache-Control"] = "no-store, private"
    resp.headers["Content-Disposition"] = f"inline; filename=prescription-{prescription_id}"
    return resp
