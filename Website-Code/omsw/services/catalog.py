"""CatalogService — what guests and customers may see (UC-03, UC-04, UC-05)."""
from .. import clock
from ..repositories.products import ProductRepository


def today():
    return clock.today()


def is_available(product, on=None) -> bool:
    """Sellable now: active, not expired and with stock."""
    on = on or today()
    expiry = product["expiry_date"]
    not_expired = expiry is None or str(expiry) >= on.isoformat()
    return bool(product["is_active"]) and not_expired and product["quantity_in_stock"] > 0


def availability(product):
    """(label, css modifier) shown on lists and details (FR-019, FR-020)."""
    qty = product["quantity_in_stock"]
    if qty <= 0:
        return "Out of stock", "out"
    if qty <= product["reorder_level"]:
        return f"Only {qty} left", "low"
    return "In stock", "in"


class CatalogService:
    def __init__(self):
        self.products = ProductRepository()

    def categories(self):
        return self.products.categories()

    def delivery_terms(self):
        """Delivery fee and free-delivery threshold for storefront copy, read from settings (FR-082)."""
        from ..domain import money
        from ..repositories.settings import SettingsRepository
        settings = SettingsRepository()
        return {"fee": money(settings.get_decimal("delivery_fee")),
                "free_from": money(settings.get_decimal("free_delivery_threshold"))}

    def category(self, category_id):
        return self.products.category(category_id)

    def category_products(self, category_id):
        return self.products.find_active_by_category(category_id, today())

    def search(self, keyword, category_id=None, in_stock_only=False):
        keyword = (keyword or "").strip()[:100]
        return self.products.search_active(keyword, category_id, in_stock_only, today())

    def featured(self, limit=8):
        return self.products.featured(today(), limit)

    def product(self, product_id):
        return self.products.find_sellable(product_id, today())
