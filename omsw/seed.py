"""Fictional demo catalogue for a first run (flask --app omsw seed-demo).

Everything here is invented sample data: the manufacturer is fictional, prices and stock levels are examples, and no
user accounts or passwords are created (use create-admin for the pharmacist account). Products are added through
ProductAdminService, so they are validated, audited and checked for low stock exactly like products an admin adds.
"""
from datetime import timedelta

from . import clock
from .db import get_db

MAKER = "Nile Demo Labs (fictional)"

CATEGORIES = [
    ("Pain Relief", "Tablets and syrups for pain and fever."),
    ("Antibiotics", "Prescription-only medicines; a valid prescription is checked by the pharmacist."),
    ("Vitamins & Supplements", "Daily vitamins and minerals."),
    ("Cold & Flu", "Relief for colds, coughs and congestion."),
    ("Skin Care", "Creams and ointments."),
]

# (category, name, dosage form, price, stock, reorder level, prescription only, months to expiry, description)
PRODUCTS = [
    ("Pain Relief", "Paracetamol 500 mg", "Tablet", "45.00", 120, 20, False, 24, "Box of 20 tablets. Demo product."),
    ("Pain Relief", "Ibuprofen 400 mg", "Tablet", "38.50", 60, 15, False, 18, "Box of 20 film-coated tablets. Demo product."),
    ("Pain Relief", "Paracetamol Syrup 120 mg/5 ml", "Syrup", "32.00", 8, 10, False, 12, "100 ml bottle for children. Demo product."),
    ("Antibiotics", "Amoxicillin 500 mg", "Capsule", "120.00", 40, 10, True, 24, "Box of 16 capsules. Prescription only. Demo product."),
    ("Antibiotics", "Azithromycin 250 mg", "Tablet", "155.00", 25, 8, True, 24, "Box of 6 tablets. Prescription only. Demo product."),
    ("Vitamins & Supplements", "Vitamin C 1000 mg", "Effervescent tablet", "95.00", 75, 15, False, 18, "Tube of 20 effervescent tablets. Demo product."),
    ("Vitamins & Supplements", "Vitamin D3 1000 IU", "Capsule", "110.00", 50, 10, False, 24, "Box of 30 capsules. Demo product."),
    ("Cold & Flu", "Cough Syrup 100 ml", "Syrup", "48.00", 35, 10, False, 12, "Non-drowsy formula. Demo product."),
    ("Cold & Flu", "Saline Nasal Spray", "Spray", "40.00", 30, 10, False, 18, "20 ml spray. Demo product."),
    ("Skin Care", "Moisturising Cream 50 g", "Cream", "65.00", 20, 5, False, 24, "Fragrance-free. Demo product."),
]


class CatalogueNotEmpty(Exception):
    pass


def seed_demo() -> tuple[int, int]:
    """Adds the demo categories and products. Refuses when the catalogue already has products, so it can never
    duplicate or overwrite a real catalogue. Returns (categories added, products added)."""
    from .services.products_admin import ProductAdminService
    db = get_db()
    if db.execute("SELECT COUNT(*) FROM products").fetchone()[0]:
        raise CatalogueNotEmpty("The catalogue already has products; seed-demo only fills an empty catalogue.")
    svc = ProductAdminService()
    existing = {r["name"]: r["category_id"] for r in db.execute("SELECT category_id, name FROM categories")}
    added_categories = 0
    for name, description in CATEGORIES:
        if name not in existing:
            existing[name] = svc.add_category({"name": name, "description": description}, None)
            added_categories += 1
    today = clock.today()
    for cat, name, form, price, stock, reorder, rx, months, description in PRODUCTS:
        svc.create({"category_id": str(existing[cat]), "name": name, "manufacturer": MAKER, "description": description,
                    "dosage_form": form, "price": price, "initial_stock": str(stock), "reorder_level": str(reorder),
                    "requires_prescription": "1" if rx else "",
                    "expiry_date": (today + timedelta(days=30 * months)).isoformat()}, None, None)
    return added_categories, len(PRODUCTS)
