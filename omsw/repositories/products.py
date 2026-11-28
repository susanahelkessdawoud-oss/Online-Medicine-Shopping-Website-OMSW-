"""ProductRepository — products joined with their inventory row and category. Parameterised SQL only (NFR-014)."""
from ..db import get_db

BASE = """
SELECT p.*, c.name AS category_name, i.quantity_in_stock, i.reorder_level, i.expiry_date, i.inventory_id
FROM products p
JOIN categories c ON c.category_id = p.category_id
JOIN inventory i ON i.product_id = p.product_id
"""
# FR-021 / FR-073 / NFR-005: only active, non-expired products are visible to guests and customers.
SELLABLE = " p.is_active = 1 AND (i.expiry_date IS NULL OR i.expiry_date >= ?) "


def like_pattern(keyword: str) -> str:
    """Escape LIKE wildcards so user input is matched literally."""
    k = keyword.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{k}%"


class ProductRepository:
    def __init__(self, db=None):
        self.db = db or get_db()

    def categories(self):
        return self.db.execute(
            "SELECT c.*, (SELECT COUNT(*) FROM products p WHERE p.category_id = c.category_id AND p.is_active = 1)"
            " AS product_count FROM categories c ORDER BY c.name").fetchall()

    def category(self, category_id):
        return self.db.execute("SELECT * FROM categories WHERE category_id = ?", (category_id,)).fetchone()

    def find_active_by_category(self, category_id, today):
        return self.db.execute(BASE + " WHERE p.category_id = ? AND" + SELLABLE + " ORDER BY p.name",
                               (category_id, today.isoformat())).fetchall()

    def search_active(self, keyword, category_id, in_stock_only, today):
        sql = BASE + " WHERE" + SELLABLE
        params = [today.isoformat()]
        if keyword:
            pat = like_pattern(keyword)
            sql += (" AND (p.name LIKE ? ESCAPE '\\' OR p.manufacturer LIKE ? ESCAPE '\\'"
                    " OR c.name LIKE ? ESCAPE '\\')")
            params += [pat, pat, pat]
        if category_id:
            sql += " AND p.category_id = ?"
            params.append(category_id)
        if in_stock_only:
            sql += " AND i.quantity_in_stock > 0"
        return self.db.execute(sql + " ORDER BY p.name LIMIT 200", params).fetchall()

    def featured(self, today, limit):
        """Newest sellable products that are in stock (storefront "Featured medicines")."""
        return self.db.execute(BASE + " WHERE" + SELLABLE + " AND i.quantity_in_stock > 0 ORDER BY p.product_id DESC LIMIT ?",
                               (today.isoformat(), limit)).fetchall()

    def find_sellable(self, product_id, today):
        return self.db.execute(BASE + " WHERE p.product_id = ? AND" + SELLABLE, (product_id, today.isoformat())).fetchone()

    def find_by_id(self, product_id):
        """Any product, including inactive or expired ones (admin views, order history)."""
        return self.db.execute(BASE + " WHERE p.product_id = ?", (product_id,)).fetchone()
