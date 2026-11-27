"""ProductAdminService — admin product and category management (UC-13, UC-14; FR-064..FR-068, FR-074)."""
from datetime import date
from decimal import Decimal, InvalidOperation

from flask import current_app

from .. import clock
from ..adapters.file_storage import ProductImageStore, StorageError
from ..db import get_db, transaction
from ..repositories.products import ProductRepository
from ..repositories.settings import SettingsRepository
from . import audit, validation
from .alerts import check_low_stock
from .validation import ValidationError

PRODUCT_FIELDS = ("name", "category_id", "manufacturer", "description", "price", "dosage_form",
                  "requires_prescription", "image_url", "is_active")


def snapshot(row):
    """Audit view of a product with its inventory values."""
    if row is None:
        return None
    keys = PRODUCT_FIELDS + ("quantity_in_stock", "reorder_level", "expiry_date")
    return {k: row[k] for k in keys if k in row.keys()}


def _non_negative_int(errors, field, raw, default=None):
    raw = (raw or "").strip()
    if raw == "" and default is not None:
        return default
    try:
        value = int(raw)
    except ValueError:
        value = -1
    if value < 0:
        errors[field] = "Enter a whole number, 0 or more."
    return value


class ProductAdminService:
    def __init__(self):
        self.db = get_db()
        self.products = ProductRepository(self.db)
        self.settings = SettingsRepository(self.db)
        self.images = ProductImageStore(current_app.config["PRODUCT_IMAGE_FOLDER"])

    # ---- validation (FR-065) -------------------------------------------------------------------
    def validate(self, form, creating: bool):
        errors = {}
        v = {"name": validation.require(errors, "name", form.get("name"), "Enter the product name.", max_len=150)}
        try:
            cat_id = int(form.get("category_id") or 0)
        except ValueError:
            cat_id = 0
        if not self.products.category(cat_id):
            errors["category_id"] = "Choose a category."
        v["category_id"] = cat_id
        v["manufacturer"] = (form.get("manufacturer") or "").strip()[:100] or None
        v["description"] = (form.get("description") or "").strip()[:4000] or None
        v["dosage_form"] = (form.get("dosage_form") or "").strip()[:40] or None
        try:
            price = Decimal((form.get("price") or "").strip()).quantize(Decimal("0.01"))
            if price <= 0 or price >= Decimal("100000000"):
                raise InvalidOperation
        except (InvalidOperation, ValueError):
            errors["price"] = "Enter a price greater than 0, for example 45.00."
            price = None
        v["price"] = price
        v["requires_prescription"] = 1 if form.get("requires_prescription") else 0
        default_reorder = self.settings.get_int("default_reorder_level")
        v["reorder_level"] = _non_negative_int(errors, "reorder_level", form.get("reorder_level"), default_reorder)
        if creating:
            v["initial_stock"] = _non_negative_int(errors, "initial_stock", form.get("initial_stock"))
        try:
            expiry = date.fromisoformat((form.get("expiry_date") or "").strip())
            if expiry <= clock.today():
                errors["expiry_date"] = "The expiry date must be in the future."
        except ValueError:
            errors["expiry_date"] = "Enter the expiry date in the future (YYYY-MM-DD)."
            expiry = None
        v["expiry_date"] = expiry.isoformat() if expiry else None
        return v, errors

    def _image(self, upload, errors):
        if upload is None or not upload.filename:
            return None
        try:
            return "/media/products/" + self.images.save(upload.read())
        except StorageError as exc:
            errors["image"] = str(exc)
            return None

    # ---- products ------------------------------------------------------------------------------
    def create(self, form, upload, admin_id) -> int:
        v, errors = self.validate(form, creating=True)
        image_url = self._image(upload, errors) if not errors else None
        if errors:
            raise ValidationError(errors)
        with transaction():
            pid = self.db.execute(
                "INSERT INTO products (category_id, name, manufacturer, description, price, dosage_form,"
                " requires_prescription, image_url, is_active) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)",
                (v["category_id"], v["name"], v["manufacturer"], v["description"], str(v["price"]), v["dosage_form"],
                 v["requires_prescription"], image_url)).lastrowid
            self.db.execute("INSERT INTO inventory (product_id, quantity_in_stock, reorder_level, expiry_date, updated_at)"
                            " VALUES (?, ?, ?, ?, ?)",
                            (pid, v["initial_stock"], v["reorder_level"], v["expiry_date"], clock.iso(clock.now())))
            audit.record(admin_id, "PRODUCT", pid, "CREATE", None, snapshot(self.products.find_by_id(pid)))
            check_low_stock(self.db, pid)            # a new product can start at or below its reorder level
        return pid

    def update(self, product_id, form, upload, admin_id):
        before = self.products.find_by_id(product_id)
        if before is None:
            raise LookupError(product_id)
        v, errors = self.validate(form, creating=False)
        image_url = self._image(upload, errors) if not errors else None
        if errors:
            raise ValidationError(errors)
        with transaction():
            # FR-066: price changes apply to carts and future orders only; order_items keep their unit_price.
            self.db.execute(
                "UPDATE products SET category_id = ?, name = ?, manufacturer = ?, description = ?, price = ?,"
                " dosage_form = ?, requires_prescription = ?, image_url = COALESCE(?, image_url) WHERE product_id = ?",
                (v["category_id"], v["name"], v["manufacturer"], v["description"], str(v["price"]), v["dosage_form"],
                 v["requires_prescription"], image_url, product_id))
            self.db.execute("UPDATE inventory SET reorder_level = ?, expiry_date = ?, updated_at = ? WHERE product_id = ?",
                            (v["reorder_level"], v["expiry_date"], clock.iso(clock.now()), product_id))
            after = self.products.find_by_id(product_id)
            audit.record(admin_id, "PRODUCT", product_id, "UPDATE", snapshot(before), snapshot(after))
            check_low_stock(self.db, product_id)     # the reorder level may have changed

    def soft_delete(self, product_id, admin_id):
        """FR-067 / NFR-007: hidden from the store, never physically deleted."""
        before = self.products.find_by_id(product_id)
        if before is None:
            raise LookupError(product_id)
        with transaction():
            self.db.execute("UPDATE products SET is_active = 0 WHERE product_id = ?", (product_id,))
            self.db.execute("DELETE FROM cart_items WHERE product_id = ?", (product_id,))
            audit.record(admin_id, "PRODUCT", product_id, "DELETE", snapshot(before),
                         snapshot(self.products.find_by_id(product_id)))

    def restore(self, product_id, admin_id):
        before = self.products.find_by_id(product_id)
        if before is None:
            raise LookupError(product_id)
        with transaction():
            self.db.execute("UPDATE products SET is_active = 1 WHERE product_id = ?", (product_id,))
            audit.record(admin_id, "PRODUCT", product_id, "RESTORE", snapshot(before),
                         snapshot(self.products.find_by_id(product_id)))

    def list_all(self, keyword=""):
        sql = ("SELECT p.*, c.name AS category_name, i.quantity_in_stock, i.reorder_level, i.expiry_date"
               " FROM products p JOIN categories c USING(category_id) JOIN inventory i USING(product_id)")
        params = []
        if keyword:
            from ..repositories.products import like_pattern
            sql += " WHERE p.name LIKE ? ESCAPE '\\' OR p.manufacturer LIKE ? ESCAPE '\\'"
            params = [like_pattern(keyword)] * 2
        return self.db.execute(sql + " ORDER BY p.is_active DESC, p.name", params).fetchall()

    # ---- categories (FR-068) -------------------------------------------------------------------
    def _category_values(self, form, exclude_id=None):
        errors = {}
        name = validation.require(errors, "name", form.get("name"), "Enter the category name.", max_len=80)
        desc = (form.get("description") or "").strip()[:255] or None
        if name and self.db.execute("SELECT 1 FROM categories WHERE name = ? COLLATE NOCASE AND category_id IS NOT ?",
                                    (name, exclude_id)).fetchone():
            errors["name"] = f"A category named “{name}” already exists."
        if errors:
            raise ValidationError(errors)
        return name, desc

    def add_category(self, form, admin_id) -> int:
        name, desc = self._category_values(form)
        with transaction():
            cid = self.db.execute("INSERT INTO categories (name, description) VALUES (?, ?)", (name, desc)).lastrowid
            audit.record(admin_id, "CATEGORY", cid, "CREATE", None, {"name": name, "description": desc})
        return cid

    def rename_category(self, category_id, form, admin_id):
        before = self.products.category(category_id)
        if before is None:
            raise LookupError(category_id)
        name, desc = self._category_values(form, exclude_id=category_id)
        with transaction():
            self.db.execute("UPDATE categories SET name = ?, description = ? WHERE category_id = ?", (name, desc, category_id))
            audit.record(admin_id, "CATEGORY", category_id, "UPDATE", before, {"name": name, "description": desc})

    def delete_category(self, category_id, admin_id):
        before = self.products.category(category_id)
        if before is None:
            raise LookupError(category_id)
        n = self.db.execute("SELECT COUNT(*) FROM products WHERE category_id = ?", (category_id,)).fetchone()[0]
        if n:
            raise ValidationError({"category": f"“{before['name']}” contains products ({n}). Move or delete them first."})
        with transaction():
            self.db.execute("DELETE FROM categories WHERE category_id = ?", (category_id,))
            audit.record(admin_id, "CATEGORY", category_id, "DELETE", before, None)
