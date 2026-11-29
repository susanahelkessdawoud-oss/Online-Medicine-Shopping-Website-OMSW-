"""End-to-end journeys in headless Chrome (NFR-021, NFR-022, NFR-032; UC-01, UC-05..UC-11, UC-15)."""
import re

import pytest

PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"


def outbox_link(live, path):
    msgs = live["app"].extensions["notifier"].messages
    for m in reversed(msgs):
        found = re.search(rf"http://[^\s]+({path}/[A-Za-z0-9_\-]+)", m.body)
        if found:
            return found.group(1)
    raise AssertionError(f"no {path} link in outbox")


def log_in(page, email, password):
    page.goto("/login")
    page.get_by_label("E-mail").fill(email)
    page.get_by_label("Password").fill(password)
    page.get_by_role("button", name="Log in").click()


def log_out(page):
    page.get_by_role("button", name="Log out").click()


def test_guest_registers_verifies_and_orders_with_cash(page, live):
    page.goto("/")
    page.get_by_role("link", name=re.compile("Pain Relief")).click()
    page.get_by_role("link", name="Paracetamol 500 mg").first.click()
    page.get_by_role("button", name="Add to cart").click()
    assert "/login" in page.url                                            # FR-027
    page.get_by_role("link", name="Create an account").click()
    page.get_by_label("Full name").fill("Mona Adel")
    page.get_by_label("E-mail").fill("mona@example.com")
    page.get_by_label("Mobile phone").fill("01012345678")
    page.get_by_label("Password", exact=True).fill("Secure123")
    page.get_by_label("Repeat password").fill("Secure123")
    page.get_by_role("button", name="Create account").click()
    assert page.get_by_text("We sent a verification link").is_visible()
    page.goto(outbox_link(live, "/verify"))
    assert page.get_by_role("heading", name="Account activated").is_visible()
    log_in(page, "mona@example.com", "Secure123")
    page.get_by_role("link", name="My account").click()
    page.get_by_label("Street and building").fill("5 Nile Corniche")
    page.get_by_label("City").fill("Cairo")
    page.get_by_role("button", name="Add address").click()
    page.goto("/search?q=paracetamol")
    page.get_by_role("link", name="Paracetamol 500 mg").first.click()
    page.get_by_label("Quantity").fill("2")
    page.get_by_role("button", name="Add to cart").click()
    assert page.get_by_text("120.00 EGP").first.is_visible()              # 2 x 45 + 30 delivery
    page.get_by_role("link", name="Go to checkout").click()
    page.get_by_role("button", name="Place order").click()
    heading = page.get_by_role("heading", name=re.compile(r"Order OMS-\d{4}-\d{6} received"))
    assert heading.is_visible()
    page.get_by_role("link", name="View order").click()
    assert page.get_by_text("Pending").first.is_visible()
    log_out(page)


def test_rx_order_approved_by_pharmacist(page, live):
    log_in(page, "mona@example.com", "Secure123")
    page.goto("/search?q=amoxicillin")
    page.get_by_role("link", name="Amoxicillin 500 mg").first.click()
    page.get_by_role("button", name="Add to cart").click()
    page.get_by_role("link", name="Go to checkout").click()
    page.get_by_role("button", name="Place order").click()                 # without a prescription
    assert page.get_by_text("Upload the prescription").first.is_visible()
    page.get_by_label("Prescription file").set_input_files(
        {"name": "rx.pdf", "mimeType": "application/pdf", "buffer": PDF})
    page.get_by_label("Credit card").check()
    page.get_by_label("Name on card").fill("Mona Adel")
    page.get_by_label("Card number").fill("4242 4242 4242 4242")
    page.get_by_label("Expiry (MM/YY)").fill("12/30")
    page.get_by_label("Security code").fill("123")
    page.get_by_role("button", name="Place order").click()
    assert page.get_by_text("Awaiting prescription").first.is_visible()
    number = re.search(r"OMS-\d{4}-\d{6}", page.content()).group(0)
    log_out(page)

    log_in(page, "admin@example.com", "Admin1234")
    assert page.get_by_role("heading", name="Dashboard").is_visible()      # FR-009
    page.get_by_role("navigation", name="Admin sections").get_by_role("link", name="Prescriptions").click()
    assert page.get_by_text(number).is_visible()
    page.get_by_role("button", name="Approve and confirm order").click()
    assert page.get_by_text("Prescription approved").is_visible()
    log_out(page)

    log_in(page, "mona@example.com", "Secure123")
    page.goto("/orders")
    row = page.get_by_role("row", name=re.compile(number))
    assert row.get_by_text("Confirmed").is_visible()
    log_out(page)


def test_admin_moves_order_forward_and_restocks(page, live):
    log_in(page, "admin@example.com", "Admin1234")
    page.goto("/admin/orders?status=PENDING")
    page.locator("table a").first.click()
    for label in ("Mark as confirmed", "Mark as shipped", "Mark as delivered"):
        page.get_by_role("button", name=label).click()
        assert page.get_by_text("Order status updated").is_visible()
    assert page.get_by_text("Delivered").first.is_visible()
    page.get_by_role("navigation", name="Admin sections").get_by_role("link", name="Inventory").click()
    page.get_by_label("Received quantity for Ibuprofen 400 mg").fill("0")
    page.get_by_label("Received quantity for Ibuprofen 400 mg").press("Enter")
    assert page.get_by_text("positive whole number").is_visible()
    page.get_by_label("Received quantity for Ibuprofen 400 mg").fill("20")
    page.get_by_label("Received quantity for Ibuprofen 400 mg").press("Enter")
    assert page.get_by_text("New quantity: 32").is_visible()
    log_out(page)


@pytest.mark.parametrize("path", ["/", "/category/1", "/product/1", "/search?q=500", "/login", "/register"])
def test_no_horizontal_scroll_at_360px(browser, live, path):
    ctx = browser.new_context(base_url=live["url"], viewport={"width": 360, "height": 740})
    pg = ctx.new_page()
    pg.goto(path)
    overflow = pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
    ctx.close()
    assert overflow <= 0, f"{path} overflows by {overflow}px"


def test_cart_and_checkout_fit_360px(browser, live):
    ctx = browser.new_context(base_url=live["url"], viewport={"width": 360, "height": 740})
    pg = ctx.new_page()
    log_in(pg, "mona@example.com", "Secure123")
    pg.goto("/product/1")
    pg.get_by_role("button", name="Add to cart").click()
    for path in ("/cart", "/checkout", "/orders", "/account"):
        pg.goto(path)
        overflow = pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
        assert overflow <= 0, f"{path} overflows by {overflow}px"
    ctx.close()


def test_post_forms_show_a_busy_state_while_the_request_runs(browser, live):
    """Loading state: while a POST is in flight the submit button is disabled and the form is aria-busy, so a
    double click sends one request. The state is recorded at pagehide, i.e. after the submit and just before the
    response replaces the page (a held navigation cannot be inspected: the page no longer runs scripts for the test)."""
    ctx = browser.new_context(base_url=live["url"])
    pg = ctx.new_page()
    pg.goto("/login")
    pg.evaluate("""window.addEventListener('pagehide', () => {
        const f = document.querySelector('main form[method=post]');
        sessionStorage.setItem('busy', f.getAttribute('aria-busy') + ',' + f.querySelector('[type=submit]').disabled);
    })""")
    pg.get_by_label("E-mail").fill("mona@example.com")
    pg.get_by_label("Password").fill("wrong-password-1")
    pg.get_by_role("button", name="Log in").click()
    pg.wait_for_load_state()
    assert pg.evaluate("sessionStorage.getItem('busy')") == "true,true"
    ctx.close()


def _overflow(pg):
    return pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")


def test_order_invoice_and_admin_pages_fit_360px(browser, live):
    """NFR-032: no page-level horizontal scrolling at 360 px on order, invoice and admin pages (wide tables scroll
    inside their own container)."""
    wide = {}
    ctx = browser.new_context(base_url=live["url"], viewport={"width": 360, "height": 740})
    pg = ctx.new_page()
    log_in(pg, "mona@example.com", "Secure123")
    pg.goto("/orders")
    order_path = pg.get_by_role("link", name=re.compile(r"OMS-\d{4}-\d{6}")).first.get_attribute("href")
    for path in (order_path, order_path + "/invoice", "/orders"):
        pg.goto(path)
        wide[path] = _overflow(pg)
    ctx.close()
    ctx = browser.new_context(base_url=live["url"], viewport={"width": 360, "height": 740})
    pg = ctx.new_page()
    log_in(pg, "admin@example.com", "Admin1234")
    order_id = order_path.rsplit("/", 1)[1]
    for path in ("/admin", "/admin/products", "/admin/categories", "/admin/orders", f"/admin/orders/{order_id}",
                 "/admin/prescriptions", "/admin/inventory", "/admin/users", "/admin/settings", "/admin/audit"):
        pg.goto(path)
        wide[path] = _overflow(pg)
    ctx.close()
    assert {p: px for p, px in wide.items() if px > 0} == {}


@pytest.mark.parametrize("path", ["/login", "/register", "/forgot-password", "/search"])
def test_every_form_control_has_a_label(page, path):
    page.goto(path)
    unlabeled = page.evaluate("""() => [...document.querySelectorAll('input, select, textarea')]
        .filter(el => el.type !== 'hidden' && el.type !== 'submit')
        .filter(el => !(el.labels && el.labels.length) && !el.getAttribute('aria-label'))
        .map(el => el.name || el.id)""")
    assert unlabeled == []
