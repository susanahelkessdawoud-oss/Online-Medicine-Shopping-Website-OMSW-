"""Admin controller: dashboard, products, categories, audit log (UC-13, UC-14). Every route is ADMIN-only (NFR-012)."""
import os

from flask import (Blueprint, abort, current_app, flash, g, redirect, render_template, request, send_from_directory,
                   url_for)

from ..db import get_db
from ..repositories.products import ProductRepository
from ..repositories.settings import SettingsRepository
from ..security import role_required
from ..services import audit
from ..services.products_admin import ProductAdminService
from ..services.validation import ValidationError

bp = Blueprint("admin", __name__, url_prefix="/admin")
media = Blueprint("media", __name__)


@media.route("/media/products/<name>")
def product_image(name):
    folder = current_app.config["PRODUCT_IMAGE_FOLDER"]
    if os.path.basename(name) != name:
        abort(404)
    return send_from_directory(folder, name, max_age=86400)


@bp.route("")
@role_required("ADMIN")
def dashboard():
    db = get_db()
    counts = {r["status"]: r["n"] for r in db.execute("SELECT status, COUNT(*) AS n FROM orders GROUP BY status")}
    alerts = db.execute(
        "SELECT a.*, p.name, i.quantity_in_stock, i.reorder_level FROM stock_alerts a"
        " JOIN products p USING(product_id) JOIN inventory i USING(product_id)"
        " WHERE a.is_resolved = 0 ORDER BY a.created_at").fetchall()
    pending_rx = db.execute("SELECT COUNT(*) FROM prescriptions WHERE status = 'PENDING'").fetchone()[0]
    recent = db.execute("SELECT o.*, u.full_name FROM orders o JOIN users u USING(user_id)"
                        " ORDER BY o.order_date DESC, o.order_id DESC LIMIT 8").fetchall()
    return render_template("admin/dashboard.html", counts=counts, alerts=alerts, pending_rx=pending_rx, recent=recent)


# ---- products --------------------------------------------------------------------------------
@bp.route("/products")
@role_required("ADMIN")
def products():
    q = request.args.get("q", "").strip()
    return render_template("admin/products/list.html", products=ProductAdminService().list_all(q), q=q)


def _product_form(product=None, errors=None, form=None, status=200):
    repo = ProductRepository()
    if form is None:
        if product is not None:
            form = dict(product)
            form["price"] = f"{product['price']:.2f}"
        else:
            form = {"reorder_level": SettingsRepository().get("default_reorder_level")}
    return render_template("admin/products/form.html", product=product, categories=repo.categories(),
                           errors=errors or {}, form=form), status


@bp.route("/products/new", methods=["GET", "POST"])
@role_required("ADMIN")
def new_product():
    if request.method == "POST":
        try:
            pid = ProductAdminService().create(request.form, request.files.get("image"), g.user["user_id"])
        except ValidationError as exc:
            return _product_form(errors=exc.errors, form=request.form, status=400)
        flash("Product added.", "success")
        return redirect(url_for("admin.edit_product", product_id=pid))
    return _product_form()


@bp.route("/products/<int:product_id>/edit", methods=["GET", "POST"])
@role_required("ADMIN")
def edit_product(product_id):
    product = ProductRepository().find_by_id(product_id)
    if product is None:
        abort(404)
    if request.method == "POST":
        try:
            ProductAdminService().update(product_id, request.form, request.files.get("image"), g.user["user_id"])
        except ValidationError as exc:
            return _product_form(product, exc.errors, request.form, 400)
        flash("Product saved. Price changes apply to carts and new orders only.", "success")
        return redirect(url_for("admin.edit_product", product_id=product_id))
    return _product_form(product)


@bp.route("/products/<int:product_id>/delete", methods=["POST"])
@role_required("ADMIN")
def delete_product(product_id):
    try:
        ProductAdminService().soft_delete(product_id, g.user["user_id"])
    except LookupError:
        abort(404)
    flash("Product removed from the store. It stays in past orders and can be restored.", "success")
    return redirect(url_for("admin.products"))


@bp.route("/products/<int:product_id>/restore", methods=["POST"])
@role_required("ADMIN")
def restore_product(product_id):
    try:
        ProductAdminService().restore(product_id, g.user["user_id"])
    except LookupError:
        abort(404)
    flash("Product is visible in the store again.", "success")
    return redirect(url_for("admin.products"))


# ---- categories ------------------------------------------------------------------------------
def _categories_page(errors=None, status=200, form=None):
    return render_template("admin/categories.html", categories=ProductRepository().categories(),
                           errors=errors or {}, form=form or {}), status


@bp.route("/categories", methods=["GET", "POST"])
@role_required("ADMIN")
def categories():
    if request.method == "POST":
        try:
            ProductAdminService().add_category(request.form, g.user["user_id"])
        except ValidationError as exc:
            return _categories_page(exc.errors, 400, request.form)
        flash("Category added.", "success")
        return redirect(url_for("admin.categories"))
    return _categories_page()


@bp.route("/categories/<int:category_id>", methods=["POST"])
@role_required("ADMIN")
def rename_category(category_id):
    try:
        ProductAdminService().rename_category(category_id, request.form, g.user["user_id"])
    except LookupError:
        abort(404)
    except ValidationError as exc:
        return _categories_page({f"cat{category_id}_{k}": v for k, v in exc.errors.items()}, 400)
    flash("Category saved.", "success")
    return redirect(url_for("admin.categories"))


@bp.route("/categories/<int:category_id>/delete", methods=["POST"])
@role_required("ADMIN")
def delete_category(category_id):
    try:
        ProductAdminService().delete_category(category_id, g.user["user_id"])
    except LookupError:
        abort(404)
    except ValidationError as exc:
        return _categories_page(exc.errors, 400)
    flash("Category removed.", "success")
    return redirect(url_for("admin.categories"))


@bp.route("/audit")
@role_required("ADMIN")
def audit_log():
    entity = request.args.get("entity") or None
    return render_template("admin/audit.html", rows=audit.recent(200, entity), entity=entity)
