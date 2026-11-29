"""Runs one real prescription order through the OMSW app (test configuration, temporary database) and dumps the
resulting rows. OBJ-01 is drawn from this output, so every attribute value in the object diagram is produced by
the code, not typed by hand."""
import io, json, os, sys, tempfile
REPO = os.getcwd()  # run from the Website-Code folder
sys.path.insert(0, REPO)
from tests.conftest import make_user, make_address, make_category, make_product, login, post_form  # noqa
from omsw import create_app
from omsw.config import TestConfig
from omsw.db import get_db, init_db

tmp = tempfile.mkdtemp()
class Cfg(TestConfig):
    DATABASE = os.path.join(tmp, 'snap.sqlite3')
    UPLOAD_FOLDER = os.path.join(tmp, 'uploads')
    PRODUCT_IMAGE_FOLDER = os.path.join(tmp, 'img')
app = create_app(Cfg)
with app.app_context():
    init_db()
cat = make_category(app, 'Antibiotics')
amox = make_product(app, cat, 'Amoxicillin 500 mg', '120.00', stock=30, rx=True, manufacturer='EIPICO')
para = make_product(app, cat, 'Paracetamol 500 mg', '45.00', stock=50)
uid = make_user(app, email='mona@example.com', name='Mona Hassan')
aid = make_address(app, uid, street='12 Tahrir St', city='Cairo')
c = app.test_client()
login(c, 'mona@example.com')
post_form(c, f'/cart/add/{amox}', {'quantity': '2'}, get_url=f'/product/{amox}')
post_form(c, f'/cart/add/{para}', {'quantity': '1'}, get_url=f'/product/{para}')
r = post_form(c, '/checkout', {'address_id': str(aid), 'payment_method': 'CARD', 'card_name': 'Mona Hassan',
              'card_number': '4242424242424242', 'card_expiry': '12/30', 'card_cvc': '123',
              'prescription': (io.BytesIO(b'%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n'), 'rx.pdf')},
              content_type='multipart/form-data')
assert r.status_code == 302, r.status_code
out = {}
with app.app_context():
    db = get_db()
    q = lambda sql: [dict(x) for x in db.execute(sql).fetchall()]
    out['user'] = q('SELECT user_id, full_name, email, role, is_active FROM users')
    out['address'] = q('SELECT * FROM addresses')
    out['category'] = q('SELECT * FROM categories')
    out['products'] = q('SELECT product_id, name, price, requires_prescription, is_active FROM products')
    out['inventory'] = q('SELECT product_id, quantity_in_stock, reorder_level FROM inventory')
    out['orders'] = q('SELECT * FROM orders')
    out['items'] = q('SELECT * FROM order_items')
    out['history'] = q('SELECT * FROM order_status_history')
    out['payments'] = q('SELECT payment_id, order_id, amount, method, status, transaction_ref, paid_at FROM payments')
    out['rx'] = q('SELECT prescription_id, order_id, user_id, original_name, content_type, status, reviewed_by FROM prescriptions')
    out['cart_items'] = q('SELECT COUNT(*) AS n FROM cart_items')
json.dump(out, open(sys.argv[1] if len(sys.argv) > 1 else 'obj_snapshot.json', 'w'), indent=1, default=str)
print(json.dumps(out, indent=1, default=str))
