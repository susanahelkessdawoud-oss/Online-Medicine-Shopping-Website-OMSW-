"""Response-time smoke test (NFR-001, NFR-002) on a 300-product catalogue, single user, in-process.
This checks the application's own processing time; it is not a load test (NFR-003 needs one)."""
import time

from omsw.db import get_db
from tests.conftest import login, make_category, make_user, post_form


def test_pages_and_cart_are_fast(app, client):
    cats = [make_category(app, f"Category {i}") for i in range(10)]
    with app.app_context():
        db = get_db()
        for n in range(300):
            pid = db.execute("INSERT INTO products (category_id, name, manufacturer, price) VALUES (?, ?, 'Maker', 10)",
                             (cats[n % 10], f"Medicine {n:03d} 500 mg")).lastrowid
            db.execute("INSERT INTO inventory (product_id, quantity_in_stock, reorder_level, expiry_date)"
                       " VALUES (?, 100, 10, '2099-01-01')", (pid,))
    make_user(app)
    login(client)

    def timed(fn):
        start = time.perf_counter()
        resp = fn()
        return time.perf_counter() - start, resp

    for url in ("/", f"/category/{cats[0]}", "/search?q=500", "/product/1"):
        worst = max(timed(lambda: client.get(url))[0] for _ in range(5))
        assert worst < 3.0, f"{url} took {worst:.2f}s"                      # NFR-001
    elapsed, resp = timed(lambda: post_form(client, "/cart/add/1", {"quantity": "2"}, get_url="/product/1"))
    assert resp.status_code == 302 and elapsed < 1.0                          # NFR-002 (add + bill)
    elapsed, resp = timed(lambda: client.get("/cart"))
    assert resp.status_code == 200 and elapsed < 1.0
