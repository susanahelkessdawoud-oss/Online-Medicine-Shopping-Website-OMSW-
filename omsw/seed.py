"""Demo catalogue for a first run (flask --app omsw seed-demo), modelled on the range of an Egyptian community
pharmacy.

- Product names are medicines commonly sold in Egypt; brand names belong to their owners and are used only to make
  the demo realistic. Descriptions are short, neutral texts written for this project (active ingredient, form and a
  reminder to follow the leaflet) — not copied from any website, and not medical advice.
- Prices and stock levels are demo values, not current market prices.
- No pictures are shipped: products show the site's neutral icon until the pharmacist uploads a real photo
  (Admin -> Products -> Edit). If a file omsw/seed_images/<slug>.jpg exists (a photo the team has the right to use),
  seed-demo attaches it.
- No user accounts or passwords are created (use create-admin for the pharmacist account).

Products are added through ProductAdminService, so they are validated, audited and checked for low stock exactly
like products an admin adds by hand.
"""
import os
from datetime import timedelta

from werkzeug.datastructures import FileStorage

from . import clock
from .db import get_db

IMAGES = os.path.join(os.path.dirname(__file__), "seed_images")

CATEGORIES = [
    ("Pain & Fever", "Pain relievers and fever reducers: tablets, syrups and gels."),
    ("Cold & Flu", "Relief for colds, blocked noses and sore throats."),
    ("Allergy", "Antihistamines for hay fever and allergies."),
    ("Stomach & Digestion", "Heartburn, colic and digestive care."),
    ("Antibiotics", "Prescription-only medicines; the pharmacist checks your prescription before dispatch."),
    ("Chronic Care", "Diabetes, blood pressure and cholesterol medicines (prescription only)."),
    ("Vitamins & Supplements", "Daily vitamins, minerals and calcium."),
    ("Skin Care", "Creams and ointments for skin and wound care."),
    ("Baby & Mother", "Gentle care for babies and young children."),
]

LEAFLET = "Read the leaflet before use and follow your doctor's or pharmacist's advice."
RX = "Prescription only: upload your prescription at checkout; our pharmacist checks it before dispatch."

# (slug, category, name, manufacturer, dosage form, price, stock, reorder level, Rx, months to expiry, description)
PRODUCTS = [
    ("panadol", "Pain & Fever", "Panadol 500 mg", "GSK", "Tablet", "42.00", 140, 20, False, 24,
     "Paracetamol 500 mg tablets for headache, body aches and fever. " + LEAFLET),
    ("panadol-extra", "Pain & Fever", "Panadol Extra", "GSK", "Tablet", "58.00", 90, 20, False, 24,
     "Paracetamol 500 mg with caffeine 65 mg. " + LEAFLET),
    ("brufen", "Pain & Fever", "Brufen 400 mg", "Abbott", "Tablet", "46.50", 70, 15, False, 24,
     "Ibuprofen 400 mg film-coated tablets, an anti-inflammatory pain reliever. Take with food. " + LEAFLET),
    ("cataflam", "Pain & Fever", "Cataflam 50 mg", "Novartis", "Tablet", "64.00", 55, 15, False, 24,
     "Diclofenac potassium 50 mg tablets for pain and inflammation. " + LEAFLET),
    ("voltaren-emulgel", "Pain & Fever", "Voltaren Emulgel 1%", "Haleon", "Gel", "89.00", 8, 10, False, 24,
     "Diclofenac gel applied to the skin over painful muscles and joints. " + LEAFLET),
    ("congestal", "Cold & Flu", "Congestal", "SEDICO", "Tablet", "36.00", 110, 20, False, 18,
     "Paracetamol, pseudoephedrine and chlorpheniramine for cold and flu symptoms. May cause drowsiness. " + LEAFLET),
    ("otrivin", "Cold & Flu", "Otrivin 0.1% Nasal Spray", "Haleon", "Nasal spray", "52.00", 45, 10, False, 24,
     "Xylometazoline nasal spray for a blocked nose. Do not use for more than 7 days. " + LEAFLET),
    ("strepsils", "Cold & Flu", "Strepsils Honey & Lemon", "Reckitt", "Lozenge", "48.00", 80, 15, False, 24,
     "Throat lozenges with amylmetacresol and dichlorobenzyl alcohol for a sore throat. " + LEAFLET),
    ("zyrtec", "Allergy", "Zyrtec 10 mg", "UCB", "Tablet", "74.00", 60, 10, False, 24,
     "Cetirizine 10 mg tablets for hay fever and allergic skin reactions. " + LEAFLET),
    ("claritine", "Allergy", "Claritine 10 mg", "Bayer", "Tablet", "79.00", 40, 10, False, 24,
     "Loratadine 10 mg tablets, a non-drowsy antihistamine. " + LEAFLET),
    ("telfast", "Allergy", "Telfast 120 mg", "Sanofi", "Tablet", "98.00", 0, 10, False, 24,
     "Fexofenadine 120 mg tablets for seasonal allergy symptoms. " + LEAFLET),
    ("antinal", "Stomach & Digestion", "Antinal 200 mg", "Amoun", "Capsule", "33.00", 95, 20, False, 24,
     "Nifuroxazide 200 mg capsules, an intestinal anti-infective for diarrhoea. Drink plenty of fluids. " + LEAFLET),
    ("gaviscon", "Stomach & Digestion", "Gaviscon Peppermint Liquid", "Reckitt", "Oral suspension", "85.00", 35, 10, False, 18,
     "Sodium alginate liquid that forms a protective layer against heartburn and reflux. " + LEAFLET),
    ("buscopan", "Stomach & Digestion", "Buscopan 10 mg", "Sanofi", "Tablet", "44.00", 65, 15, False, 24,
     "Hyoscine butylbromide 10 mg tablets for stomach cramps and colic. " + LEAFLET),
    ("nexium", "Stomach & Digestion", "Nexium 40 mg", "AstraZeneca", "Tablet", "210.00", 30, 8, True, 24,
     "Esomeprazole 40 mg gastro-resistant tablets that reduce stomach acid. " + RX),
    ("augmentin", "Antibiotics", "Augmentin 1 g", "GSK", "Tablet", "135.00", 40, 10, True, 24,
     "Amoxicillin with clavulanic acid, a broad-spectrum antibiotic. Complete the full course. " + RX),
    ("zithromax", "Antibiotics", "Zithromax 500 mg", "Pfizer", "Tablet", "165.00", 25, 8, True, 24,
     "Azithromycin 500 mg tablets, a macrolide antibiotic. " + RX),
    ("flagyl", "Antibiotics", "Flagyl 500 mg", "Sanofi", "Tablet", "28.00", 50, 10, True, 24,
     "Metronidazole 500 mg tablets for certain bacterial and parasitic infections. Avoid alcohol. " + RX),
    ("ciprobay", "Antibiotics", "Ciprobay 500 mg", "Bayer", "Tablet", "120.00", 6, 8, True, 24,
     "Ciprofloxacin 500 mg tablets, a fluoroquinolone antibiotic. " + RX),
    ("glucophage", "Chronic Care", "Glucophage 500 mg", "Merck", "Tablet", "38.00", 120, 20, True, 24,
     "Metformin 500 mg tablets for type 2 diabetes. Take with meals. " + RX),
    ("concor", "Chronic Care", "Concor 5 mg", "Merck", "Tablet", "72.00", 70, 15, True, 24,
     "Bisoprolol 5 mg tablets for high blood pressure and heart conditions. " + RX),
    ("lipitor", "Chronic Care", "Lipitor 20 mg", "Pfizer", "Tablet", "245.00", 30, 8, True, 24,
     "Atorvastatin 20 mg tablets that lower cholesterol. " + RX),
    ("centrum", "Vitamins & Supplements", "Centrum Adults", "Haleon", "Tablet", "320.00", 40, 10, False, 24,
     "Daily multivitamin and multimineral tablets. Food supplements do not replace a varied diet. " + LEAFLET),
    ("redoxon", "Vitamins & Supplements", "Redoxon Vitamin C 1000 mg", "Bayer", "Effervescent tablet", "95.00", 75, 15, False, 18,
     "Vitamin C 1000 mg effervescent tablets dissolved in water. " + LEAFLET),
    ("caltrate", "Vitamins & Supplements", "Caltrate 600 + D3", "Haleon", "Tablet", "185.00", 45, 10, False, 24,
     "Calcium 600 mg with vitamin D3 for bone health. " + LEAFLET),
    ("bepanthen", "Skin Care", "Bepanthen Ointment 5%", "Bayer", "Ointment", "68.00", 60, 10, False, 24,
     "Dexpanthenol ointment for dry, chapped skin and nappy care. " + LEAFLET),
    ("daktarin", "Skin Care", "Daktarin Cream 2%", "Janssen", "Cream", "47.00", 40, 10, False, 24,
     "Miconazole 2% cream for fungal skin infections. " + LEAFLET),
    ("fucidin", "Skin Care", "Fucidin Cream 2%", "LEO Pharma", "Cream", "78.00", 30, 8, True, 24,
     "Fusidic acid 2% cream, an antibiotic for skin infections. " + RX),
    ("sudocrem", "Baby & Mother", "Sudocrem 125 g", "Teva", "Cream", "175.00", 35, 8, False, 24,
     "Zinc oxide cream for nappy rash and minor skin irritation. " + LEAFLET),
    ("daktarin-oral-gel", "Baby & Mother", "Daktarin Oral Gel", "Janssen", "Oral gel", "55.00", 25, 8, False, 18,
     "Miconazole oral gel for oral thrush. Ask the pharmacist before using it for infants. " + LEAFLET),
    ("johnsons-shampoo", "Baby & Mother", "Johnson's Baby Shampoo 300 ml", "Kenvue", "Shampoo", "140.00", 50, 10, False, 36,
     "Mild, no-more-tears baby shampoo."),
]


class CatalogueNotEmpty(Exception):
    pass


def _picture(slug):
    path = os.path.join(IMAGES, slug + ".jpg")
    if not os.path.exists(path):
        return None
    with open(path, "rb") as fh:
        data = fh.read()
    import io
    return FileStorage(stream=io.BytesIO(data), filename=slug + ".jpg", content_type="image/jpeg")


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
    for slug, cat, name, maker, form, price, stock, reorder, rx, months, description in PRODUCTS:
        svc.create({"category_id": str(existing[cat]), "name": name, "manufacturer": maker, "description": description,
                    "dosage_form": form, "price": price, "initial_stock": str(stock), "reorder_level": str(reorder),
                    "requires_prescription": "1" if rx else "",
                    "expiry_date": (today + timedelta(days=30 * months)).isoformat()}, _picture(slug), None)
    return added_categories, len(PRODUCTS)
