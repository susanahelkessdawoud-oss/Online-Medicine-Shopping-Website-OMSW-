"""Admin inventory: stock overview and restocking (UC-15; FR-069, FR-070)."""
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from .. import clock
from ..security import role_required
from ..services.inventory import InventoryService
from ..services.validation import ValidationError

bp = Blueprint("admin_inventory", __name__, url_prefix="/admin/inventory")


def _page(errors=None, status=200):
    return render_template("admin/inventory.html", rows=InventoryService().overview(), errors=errors or {},
                           today=clock.today().isoformat()), status


@bp.route("")
@role_required("ADMIN")
def inventory():
    return _page()


@bp.route("/<int:product_id>/restock", methods=["POST"])
@role_required("ADMIN")
def restock(product_id):
    try:
        new_qty = InventoryService().restock(product_id, request.form.get("quantity", ""), g.user["user_id"])
    except LookupError:
        abort(404)
    except ValidationError as exc:
        return _page(exc.errors, 400)
    flash(f"Stock updated. New quantity: {new_qty}.", "success")
    return redirect(url_for("admin_inventory.inventory"))
