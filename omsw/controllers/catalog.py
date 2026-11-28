"""Storefront controller: home, categories, search, product details (UC-03, UC-04, UC-05)."""
from flask import Blueprint, abort, redirect, render_template, request, url_for

from ..services.cart import CartService
from ..services.catalog import CatalogService

bp = Blueprint("catalog", __name__)


@bp.route("/")
def home():
    svc = CatalogService()
    return render_template("catalog/home.html", categories=svc.categories(), delivery=svc.delivery_terms(),
                           featured=svc.featured())


@bp.route("/favicon.ico")
def favicon():
    return redirect(url_for("static", filename="favicon.svg"), 301)


@bp.route("/category/<int:category_id>")
def category(category_id):
    svc = CatalogService()
    cat = svc.category(category_id)
    if cat is None:
        abort(404)
    return render_template("catalog/category.html", category=cat, products=svc.category_products(category_id),
                           categories=svc.categories())


@bp.route("/search")
def search():
    svc = CatalogService()
    q = request.args.get("q", "")
    category_id = request.args.get("category", type=int)
    in_stock = request.args.get("in_stock") == "1"
    results = svc.search(q, category_id, in_stock)
    return render_template("catalog/search.html", q=q, results=results, categories=svc.categories(),
                           category_id=category_id, in_stock=in_stock)


@bp.route("/product/<int:product_id>")
def product(product_id):
    p = CatalogService().product(product_id)
    if p is None:
        return render_template("catalog/unavailable.html"), 404
    return render_template("catalog/product.html", p=p, max_qty=CartService().max_qty)
