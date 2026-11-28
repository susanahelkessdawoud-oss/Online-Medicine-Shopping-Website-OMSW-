"""Cart controller (UC-05). Only customers hold a cart (BR-8)."""
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from ..security import role_required
from ..services.cart import CartService, QuantityExceeded
from ..services.catalog import CatalogService
from ..services.validation import ValidationError

bp = Blueprint("cart", __name__, url_prefix="/cart")


def cart_page(status=200, error=None, problems=None):
    svc = CartService()
    lines = svc.lines(g.user["user_id"])
    return render_template("cart/cart.html", lines=lines, bill=svc.bill(lines), error=error,
                           problems=problems or {}, max_qty=svc.max_qty), status


@bp.route("")
@role_required("CUSTOMER")
def view():
    return cart_page()


@bp.route("/add/<int:product_id>", methods=["POST"])
def add(product_id):
    if g.get("user") is None:                                   # FR-027: log in, then come back to the product
        flash("Log in or create an account to add medicines to your cart.", "info")
        return redirect(url_for("auth.login", next=url_for("catalog.product", product_id=product_id)))
    if g.user["role"] != "CUSTOMER":
        abort(403)
    try:
        product = CartService().add_item(g.user["user_id"], product_id, request.form.get("quantity", "1"))
    except LookupError:
        return render_template("catalog/unavailable.html"), 404
    except (QuantityExceeded, ValidationError) as exc:
        message = (f"You can order at most {exc.allowed} of this product ({exc.reason})."
                   if isinstance(exc, QuantityExceeded) else exc.errors["quantity"])
        p = CatalogService().product(product_id)
        return render_template("catalog/product.html", p=p, cart_error=message, max_qty=CartService().max_qty), 400
    flash(f"{product['name']} added to your cart.", "success")
    return redirect(request.form.get("return_to") if request.form.get("return_to") == "/cart" else url_for("cart.view"))


@bp.route("/update/<int:product_id>", methods=["POST"])
@role_required("CUSTOMER")
def update(product_id):
    try:
        CartService().set_quantity(g.user["user_id"], product_id, request.form.get("quantity", ""))
    except LookupError:
        abort(404)
    except QuantityExceeded as exc:
        return cart_page(400, f"You can order at most {exc.allowed} of this product ({exc.reason}).")
    except ValidationError as exc:
        return cart_page(400, exc.errors["quantity"])
    return redirect(url_for("cart.view"))


@bp.route("/remove/<int:product_id>", methods=["POST"])
@role_required("CUSTOMER")
def remove(product_id):
    CartService().remove(g.user["user_id"], product_id)
    flash("Item removed from your cart.", "info")
    return redirect(url_for("cart.view"))
