"""Admin order processing and prescription review (UC-10, UC-11). ADMIN only (NFR-012)."""
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from ..security import role_required
from ..services.lifecycle import InvalidTransition, OrderLifecycle
from ..services.order_queries import STATUSES, OrderQueries, parse_date
from ..services.validation import ValidationError

bp = Blueprint("admin_orders", __name__, url_prefix="/admin")


@bp.route("/orders")
@role_required("ADMIN")
def orders():
    f = {"status": request.args.get("status") or "", "from": request.args.get("from") or "",
         "to": request.args.get("to") or "", "customer": (request.args.get("customer") or "").strip()}
    rows = OrderQueries().search(f["status"] or None, parse_date(f["from"]), parse_date(f["to"]), f["customer"] or None)
    return render_template("admin/orders/list.html", orders=rows, f=f, statuses=STATUSES)


def _detail_page(order_id, errors=None, error=None, status=200):
    d = OrderQueries().detail(order_id)
    if d is None:
        abort(404)
    return render_template("admin/orders/detail.html", **d, errors=errors or {}, error=error), status


@bp.route("/orders/<int:order_id>")
@role_required("ADMIN")
def order_detail(order_id):
    return _detail_page(order_id)


@bp.route("/orders/<int:order_id>/status", methods=["POST"])
@role_required("ADMIN")
def change_status(order_id):
    try:
        OrderLifecycle().advance(order_id, g.user["user_id"], request.form.get("status", ""), request.form.get("note"))
    except LookupError:
        abort(404)
    except InvalidTransition as exc:
        return _detail_page(order_id, error=str(exc), status=409)
    flash("Order status updated and the customer was notified.", "success")
    return redirect(url_for("admin_orders.order_detail", order_id=order_id))


@bp.route("/orders/<int:order_id>/cancel", methods=["POST"])
@role_required("ADMIN")
def cancel(order_id):
    try:
        OrderLifecycle().admin_cancel(order_id, g.user["user_id"], request.form.get("reason"))
    except LookupError:
        abort(404)
    except ValidationError as exc:
        return _detail_page(order_id, errors=exc.errors, status=400)
    except InvalidTransition as exc:
        return _detail_page(order_id, error=str(exc), status=409)
    flash("Order cancelled. Stock was restored and any card payment refunded.", "success")
    return redirect(url_for("admin_orders.order_detail", order_id=order_id))


# ---- prescriptions ---------------------------------------------------------------------------
def _queue(errors=None, error=None, status=200):
    return render_template("admin/prescriptions.html", rows=OrderQueries().pending_prescriptions(),
                           errors=errors or {}, error=error), status


@bp.route("/prescriptions")
@role_required("ADMIN")
def prescriptions():
    return _queue()


@bp.route("/prescriptions/<int:order_id>/approve", methods=["POST"])
@role_required("ADMIN")
def approve(order_id):
    try:
        OrderLifecycle().approve_prescription(order_id, g.user["user_id"])
    except LookupError:
        abort(404)
    except InvalidTransition as exc:
        return _queue(error=str(exc), status=409)
    flash("Prescription approved. The order is confirmed and the customer was notified.", "success")
    return redirect(url_for("admin_orders.prescriptions"))


@bp.route("/prescriptions/<int:order_id>/reject", methods=["POST"])
@role_required("ADMIN")
def reject(order_id):
    try:
        OrderLifecycle().reject_prescription(order_id, g.user["user_id"], request.form.get("reason"))
    except LookupError:
        abort(404)
    except ValidationError as exc:
        return _queue(errors={f"reason{order_id}": exc.errors["reason"]}, status=400)
    except InvalidTransition as exc:
        return _queue(error=str(exc), status=409)
    flash("Prescription rejected. The order was cancelled, stock restored and any card payment refunded.", "success")
    return redirect(url_for("admin_orders.prescriptions"))
