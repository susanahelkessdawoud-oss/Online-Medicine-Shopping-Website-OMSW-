"""Responsive-design evidence and screenshots for the Phase 2 report and poster.

Starts the real application on a temporary database (test configuration, the same test catalogue as tests/e2e),
drives one customer order with a prescription through headless Chrome, then visits every main page at three
viewport widths. For each page and width it records the horizontal overflow
(document.scrollWidth - clientWidth; 0 means no horizontal scrolling) and saves a screenshot.

Usage (from the Website-Code folder):
    python3 ../Phase-2/stage7-testing/scripts/capture_screens.py OUTDIR
Writes OUTDIR/*.png and OUTDIR/responsive_results.json. Needs Playwright for Python and Chrome/Chromium.
All names, e-mail addresses, products and card numbers are test inputs.
"""
import json
import os
import platform
import re
import shutil
import socket
import sys
import tempfile
import threading
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, os.getcwd())
from werkzeug.serving import make_server  # noqa: E402

from omsw import create_app  # noqa: E402
from omsw.config import TestConfig  # noqa: E402
from omsw.db import get_db, init_db  # noqa: E402

OUT = sys.argv[1] if len(sys.argv) > 1 else "screens"
CHROME = os.environ.get("OMSW_CHROME") or shutil.which("google-chrome") or shutil.which("chromium")
PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"
WIDTHS = {"mobile-360": (360, 740), "tablet-768": (768, 1024), "desktop-1280": (1280, 900)}


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def start():
    tmp = tempfile.mkdtemp()
    port = free_port()

    class Cfg(TestConfig):
        DATABASE = os.path.join(tmp, "demo.sqlite3")
        UPLOAD_FOLDER = os.path.join(tmp, "rx")
        PRODUCT_IMAGE_FOLDER = os.path.join(tmp, "img")
        BASE_URL = f"http://127.0.0.1:{port}"
        TESTING = False

    app = create_app(Cfg)
    with app.app_context():
        init_db()
        from omsw.services.accounts import AccountService
        svc = AccountService()
        svc.create_user("Head Pharmacist", "admin@example.com", "01000000001", "Admin1234", role="ADMIN", active=True)
        uid = svc.create_user("Mona Adel", "mona@example.com", "01012345678", "Secure123", active=True)
        db = get_db()
        db.execute("INSERT INTO addresses (user_id, street, city, phone, is_default) VALUES (?, '5 Nile Corniche', 'Cairo', '01012345678', 1)", (uid,))
        cats = {}
        for name, desc in (("Pain Relief", "Tablets and syrups"), ("Antibiotics", "Prescription only"), ("Vitamins", None)):
            cats[name] = db.execute("INSERT INTO categories (name, description) VALUES (?, ?)", (name, desc)).lastrowid
        exp = (date.today() + timedelta(days=365)).isoformat()
        for cat, name, price, stock, rx in (("Pain Relief", "Paracetamol 500 mg", "45.00", 50, 0),
                                            ("Pain Relief", "Ibuprofen 400 mg", "38.50", 12, 0),
                                            ("Antibiotics", "Amoxicillin 500 mg", "120.00", 30, 1),
                                            ("Vitamins", "Vitamin C 1000 mg", "95.00", 6, 0)):
            pid = db.execute("INSERT INTO products (category_id, name, manufacturer, description, price, dosage_form,"
                             " requires_prescription) VALUES (?, ?, 'Test Pharma', 'Test product', ?, 'Tablet', ?)",
                             (cats[cat], name, price, rx)).lastrowid
            db.execute("INSERT INTO inventory (product_id, quantity_in_stock, reorder_level, expiry_date) VALUES (?, ?, 10, ?)",
                       (pid, stock, exp))
        db.commit()
    server = make_server("127.0.0.1", port, app, threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return app, server, f"http://127.0.0.1:{port}"


def log_in(page, email, password):
    page.goto("/login")
    page.get_by_label("E-mail").fill(email)
    page.get_by_label("Password").fill(password)
    page.get_by_role("button", name="Log in").click()


def main():
    if not CHROME:
        sys.exit("No Chrome/Chromium found (set OMSW_CHROME)")
    from playwright.sync_api import sync_playwright
    os.makedirs(OUT, exist_ok=True)
    app, server, url = start()
    results = {"generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "chrome": CHROME,
               "python": platform.python_version(), "widths": WIDTHS, "pages": []}
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME, headless=True, args=["--no-sandbox"])
        results["browser_version"] = browser.version
        # one prescription order paid by card, so that order, prescription and admin pages have content
        ctx = browser.new_context(base_url=url, viewport={"width": 1280, "height": 900})
        pg = ctx.new_page()
        log_in(pg, "mona@example.com", "Secure123")
        for q, name, qty in (("amoxicillin", "Amoxicillin 500 mg", "1"), ("paracetamol", "Paracetamol 500 mg", "2")):
            pg.goto(f"/search?q={q}")
            pg.get_by_role("link", name=name).first.click()
            pg.get_by_label("Quantity").fill(qty)
            pg.get_by_role("button", name="Add to cart").click()
        pg.goto("/checkout")
        pg.get_by_label("Prescription file").set_input_files({"name": "rx.pdf", "mimeType": "application/pdf", "buffer": PDF})
        pg.get_by_label("Credit card").check()
        pg.get_by_label("Name on card").fill("Mona Adel")
        pg.get_by_label("Card number").fill("4242 4242 4242 4242")
        pg.get_by_label("Expiry (MM/YY)").fill("12/30")
        pg.get_by_label("Security code").fill("123")
        pg.get_by_role("button", name="Place order").click()
        order_id = re.search(r"/checkout/done/(\d+)", pg.url).group(1)
        # a second cart for the cart / checkout screenshots
        pg.goto("/search?q=ibuprofen")
        pg.get_by_role("link", name="Ibuprofen 400 mg").first.click()
        pg.get_by_role("button", name="Add to cart").click()
        cust_state = ctx.storage_state()
        ctx.close()
        ctx = browser.new_context(base_url=url, viewport={"width": 1280, "height": 900})
        pg = ctx.new_page()
        log_in(pg, "admin@example.com", "Admin1234")
        admin_state = ctx.storage_state()
        ctx.close()

        pages = [("guest", "home", "/"), ("guest", "category", "/category/1"), ("guest", "product", "/product/3"),
                 ("guest", "search", "/search?q=500"), ("guest", "login", "/login"), ("guest", "register", "/register"),
                 ("customer", "cart", "/cart"), ("customer", "checkout", "/checkout"), ("customer", "orders", "/orders"),
                 ("customer", "order-detail", f"/orders/{order_id}"), ("customer", "invoice", f"/orders/{order_id}/invoice"),
                 ("customer", "account", "/account"),
                 ("admin", "admin-dashboard", "/admin"), ("admin", "admin-products", "/admin/products"),
                 ("admin", "admin-orders", "/admin/orders"), ("admin", "admin-order-detail", f"/admin/orders/{order_id}"),
                 ("admin", "admin-prescriptions", "/admin/prescriptions"), ("admin", "admin-inventory", "/admin/inventory"),
                 ("admin", "admin-users", "/admin/users"), ("admin", "admin-settings", "/admin/settings")]
        states = {"guest": None, "customer": cust_state, "admin": admin_state}
        for wname, (w, h) in WIDTHS.items():
            for role in ("guest", "customer", "admin"):
                ctx = browser.new_context(base_url=url, viewport={"width": w, "height": h}, storage_state=states[role])
                pg = ctx.new_page()
                for r, name, path in pages:
                    if r != role:
                        continue
                    resp = pg.goto(path)
                    overflow = pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
                    nav_toggle = pg.evaluate("(() => { const t = document.querySelector('.navbar-toggler');"
                                             " return t ? getComputedStyle(t).display !== 'none' : null; })()")
                    shot = f"{name}__{wname}.png"
                    pg.screenshot(path=os.path.join(OUT, shot), full_page=(wname != "desktop-1280"))
                    results["pages"].append({"page": name, "path": path, "role": role, "viewport": wname, "status": resp.status,
                                             "overflow_px": overflow, "menu_collapsed": nav_toggle, "screenshot": shot})
                ctx.close()
        browser.close()
    server.shutdown()
    with open(os.path.join(OUT, "responsive_results.json"), "w") as fh:
        json.dump(results, fh, indent=1)
    bad = [r for r in results["pages"] if r["overflow_px"] > 0 or r["status"] != 200]
    print(f"{len(results['pages'])} page views, {len(bad)} with overflow or non-200 status")
    for r in bad:
        print("  ", r)


if __name__ == "__main__":
    main()
