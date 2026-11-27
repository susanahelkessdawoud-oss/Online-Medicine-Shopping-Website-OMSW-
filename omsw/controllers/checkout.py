"""Checkout controller (UC-06, UC-07)."""
from flask import Blueprint, abort, current_app, g, redirect, render_template, request, url_for

from ..repositories.users import UserRepository
from ..security import role_required
from ..services.cart import CartService
from ..services.inventory import InsufficientStock
from ..services.orders import EmptyCart, ItemsUnavailable, OrderService, PaymentDeclined
from ..services.validation import ValidationError
from .cart import cart_page

bp = Blueprint("checkout", __name__)


def _form(errors=None, status=200, declined=None):
    uid = g.user["user_id"]
    svc = CartService()
    lines = svc.lines(uid)
    return render_template("checkout/checkout.html", lines=lines, bill=svc.bill(lines),
                           addresses=UserRepository().addresses(uid), errors=errors or {}, form=request.form,
                           needs_rx=any(l["requires_prescription"] for l in lines), declined=declined,
                           test_mode=getattr(current_app.extensions["payment_gateway"], "is_test_mode", False)), status


@bp.route("/checkout", methods=["GET", "POST"])
@role_required("CUSTOMER")
def checkout():
    uid = g.user["user_id"]
    if request.method == "GET":
        lines = CartService().lines(uid)
        if not lines:                                                   # FR-036
            return redirect(url_for("cart.view"))
        if any(l["problem"] for l in lines):
            return cart_page(409, "Some items cannot be ordered. Fix them before checkout.",
                             {l["product_id"]: l["problem"] for l in lines if l["problem"]})
        return _form()
    try:
        order = OrderService().place_order(uid, request.form, request.files)
    except EmptyCart:
        return redirect(url_for("cart.view"))
    except ItemsUnavailable as exc:                                     # FR-038: back to the cart, items highlighted
        return cart_page(409, "Some items cannot be ordered. Nothing was charged.", exc.problems)
    except InsufficientStock as exc:
        return cart_page(409, "Some items cannot be ordered. Nothing was charged.",
                         {exc.product_id: f"Only {exc.available} available. Lower the quantity to continue."})
    except ValidationError as exc:
        return _form(exc.errors, 400)
    except PaymentDeclined:                                             # FR-045
        return _form({}, 402, declined="No order was created and nothing was charged. "
                                       "Try another card or choose cash on delivery.")
    return redirect(url_for("checkout.done", order_id=order["order_id"]))


@bp.route("/checkout/done/<int:order_id>")
@role_required("CUSTOMER")
def done(order_id):
    order = OrderService().get_for_customer(g.user["user_id"], order_id)
    if order is None:
        abort(404)
    return render_template("checkout/done.html", order=order)
