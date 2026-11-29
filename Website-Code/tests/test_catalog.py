"""Task 4 — catalogue browsing, search, product details (FR-018..FR-025, FR-073, NFR-005). TC-15..TC-19, TC-61."""
from datetime import date, timedelta

import pytest

from tests.conftest import make_category, make_product


@pytest.fixture
def catalog(app):
    pain = make_category(app, "Pain Relief")
    vit = make_category(app, "Vitamins")
    empty = make_category(app, "Baby Care")
    ids = {
        "para": make_product(app, pain, "Paracetamol 500 mg", "45.00", stock=50, manufacturer="Pharco"),
        "amox": make_product(app, pain, "Amoxicillin 500 mg", "120.50", stock=0, rx=True, manufacturer="EIPICO"),
        "old": make_product(app, pain, "Expired Aspirin", "20.00", expiry=date.today() - timedelta(days=1)),
        "hidden": make_product(app, pain, "Hidden Ibuprofen", "30.00", active=False),
        "vitc": make_product(app, vit, "Vitamin C 1000 mg", "85.00", stock=5, manufacturer="Pharco"),
    }
    return {"pain": pain, "vit": vit, "empty": empty, **ids}


def text(r):
    return r.get_data(as_text=True)


def test_home_lists_categories(client, catalog):
    html = text(client.get("/"))
    for name in ("Pain Relief", "Vitamins", "Baby Care"):
        assert name in html


def test_category_lists_products_with_price_availability_and_rx_badge(client, catalog):
    html = text(client.get(f"/category/{catalog['pain']}"))
    assert "Paracetamol 500 mg" in html and "45.00" in html and "In stock" in html
    assert "Amoxicillin 500 mg" in html and "Out of stock" in html
    assert 'class="badge badge-rx"' in html


def test_expired_and_inactive_products_are_hidden(client, catalog):
    html = text(client.get(f"/category/{catalog['pain']}"))
    assert "Expired Aspirin" not in html and "Hidden Ibuprofen" not in html
    assert "Expired Aspirin" not in text(client.get("/search?q=Aspirin"))
    for key in ("old", "hidden"):
        r = client.get(f"/product/{catalog[key]}")
        assert r.status_code == 404 and "Product not available" in text(r)


def test_empty_category_message(client, catalog):
    assert "No products in this category yet" in text(client.get(f"/category/{catalog['empty']}"))


def test_unknown_category_is_404(client, catalog):
    assert client.get("/category/9999").status_code == 404


def test_product_details(client, catalog):
    html = text(client.get(f"/product/{catalog['amox']}"))
    for part in ("Amoxicillin 500 mg", "EIPICO", "Tablet", "120.50", "Out of stock", "Prescription required"):
        assert part in html


def test_low_stock_shows_units_left(client, catalog):
    assert "Only 5 left" in text(client.get(f"/product/{catalog['vitc']}"))


@pytest.mark.parametrize("q, expected", [
    ("parac", "Paracetamol 500 mg"),          # name
    ("pharco", "Vitamin C 1000 mg"),          # manufacturer
    ("vitamins", "Vitamin C 1000 mg"),        # category name
])
def test_search_matches_name_manufacturer_and_category(client, catalog, q, expected):
    assert expected in text(client.get(f"/search?q={q}"))


def test_search_filters_by_category_and_stock(client, catalog):
    html = text(client.get(f"/search?q=pharco&category={catalog['vit']}"))
    assert "Vitamin C 1000 mg" in html and "Paracetamol 500 mg" not in html
    html = text(client.get(f"/search?q=500&in_stock=1"))
    assert "Paracetamol 500 mg" in html and "Amoxicillin 500 mg" not in html


def test_no_results_suggests_categories(client, catalog):
    html = text(client.get("/search?q=zzzz"))
    assert "No products found" in html and "Pain Relief" in html and "Vitamins" in html


@pytest.mark.parametrize("q", ["' OR 1=1 --", "%", "_", "<script>alert(1)</script>"])
def test_search_input_is_treated_as_text(client, catalog, q):
    r = client.get("/search", query_string={"q": q})
    html = text(r)
    assert r.status_code == 200 and "No products found" in html
    assert "<script>alert(1)</script>" not in html


def test_home_shows_delivery_terms_from_settings(app, client):
    """Code review PR #1 (CLAUDE.md: business values come from the settings table, never code)."""
    from omsw.db import get_db
    with app.app_context():
        db = get_db()
        db.execute("UPDATE settings SET setting_value = '25' WHERE setting_key = 'delivery_fee'")
        db.execute("UPDATE settings SET setting_value = '400' WHERE setting_key = 'free_delivery_threshold'")
    html = client.get("/").get_data(as_text=True)
    assert "25.00 EGP" in html and "400.00 EGP" in html and "30 EGP" not in html


def test_home_features_sellable_in_stock_products_with_add_to_cart(client, catalog):
    """Home page "Featured medicines": active, unexpired products that are in stock, each with an Add to cart form."""
    html = text(client.get("/"))
    assert "Featured medicines" in html
    assert "Paracetamol 500 mg" in html and "Vitamin C 1000 mg" in html
    for gone in ("Expired Aspirin", "Hidden Ibuprofen", "Amoxicillin 500 mg"):   # expired, inactive, out of stock
        assert gone not in html
    assert f'action="/cart/add/{catalog["para"]}"' in html


def test_product_cards_offer_add_to_cart_only_when_in_stock(client, catalog):
    html = text(client.get(f"/category/{catalog['pain']}"))
    assert f'action="/cart/add/{catalog["para"]}"' in html
    assert f'action="/cart/add/{catalog["amox"]}"' not in html          # out of stock: no button


def test_product_quantity_limit_comes_from_settings(app, client, catalog):
    """FR-082: the quantity field's maximum is the smaller of stock and the max_qty_per_product setting."""
    from omsw.db import get_db
    with app.app_context():
        db = get_db()
        db.execute("UPDATE settings SET setting_value = '3' WHERE setting_key = 'max_qty_per_product'")
        db.commit()
    assert 'max="3"' in text(client.get(f"/product/{catalog['para']}"))     # 50 in stock, setting 3
    assert 'max="3"' in text(client.get(f"/product/{catalog['vitc']}"))     # 5 in stock, setting 3
