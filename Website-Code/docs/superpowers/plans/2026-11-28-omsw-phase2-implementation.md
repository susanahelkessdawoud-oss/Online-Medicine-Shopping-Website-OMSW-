# OMSW Phase 2 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the Online Medicine Shopping Website described in SRS v2.0 as a working, tested Flask web application.

**Architecture:** Three-tier MVC application (SRS 2.1, Class Diagram V3). Flask blueprints are the controllers, Jinja2 templates with Bootstrap 5.3 are the views, and the model layer consists of services, plain domain functions and repositories over SQLite. External services sit behind interfaces: `PaymentGateway` (simulated test-mode gateway, TBD-06) and `Notifier` (SMTP adapter, plus an outbox adapter used in development and tests). `Inventory` notifies stock observers (Observer pattern).

**Tech Stack:** Python 3.13, Flask 3.1.3, Werkzeug 3.1.9, Jinja2, SQLite 3 (stdlib `sqlite3`), `cryptography` 50 (Fernet, prescription files at rest), Bootstrap 5.3.9 (vendored, MIT), pytest 9.1, Playwright for Python 1.63 with the installed Chrome.

**Spec:** `docs/phase2/stage1-srs/OMSW_SRS_v2.0_Phase2.docx` (FR-001 … FR-082, NFR-001 … NFR-033, BR-1 … BR-9, test cases TC-01 … TC-62); design: `docs/phase2/stage2-sequence/`, `docs/phase2/stage4-class-diagrams/`.

## Global Constraints

- Technology decision (team, 2026-11-28): Flask + SQLite replaces the Node/Express + MySQL plan of SRS 3.3; the SQL stays portable to MySQL 8. Views are server-rendered HTML + Bootstrap (rubric).
- No new third-party dependencies beyond those already installed: Flask, Werkzeug, Jinja2, itsdangerous, cryptography, pytest, playwright.
- Delivery fee 30 EGP; free when subtotal ≥ 500 EGP (BR-3, settings `delivery_fee`, `free_delivery_threshold`).
- Max 10 units of one product per order (BR-4, setting `max_qty_per_product`); default reorder level 10 (BR-5, `default_reorder_level`).
- Lock account for 15 minutes after 5 consecutive failed log-ins (FR-011); reset link valid 30 minutes, single use (FR-012); idle session time-out 30 minutes (FR-013).
- Order number format `OMS-YYYY-nnnnnn` (FR-040). Statuses: PENDING, AWAITING_RX, CONFIRMED, SHIPPED, DELIVERED, CANCELLED (SM-01).
- TBD values chosen for implementation (configurable, flagged for team confirmation): password ≥ 8 characters with a letter and a digit (TBD-01); verification link 24 h (TBD-02); prescription files JPG, PNG or PDF up to 5 MB (TBD-03); admin confirms PENDING orders (TBD-05); simulated gateway with test cards `4242424242424242` (approve) and `4000000000000002` (decline) (TBD-06).
- Passwords hashed with Werkzeug `generate_password_hash` (scrypt). bcrypt (NFR-009) is not installed; scrypt is an equivalent salted adaptive hash — recorded as a deviation.
- Card numbers and CVV are never stored or logged (NFR-011); only the gateway transaction reference is kept.
- Every state-changing form carries a CSRF token; every SQL statement is parameterised (NFR-014).
- Dates shown as DD/MM/YYYY, prices in EGP (SRS 6.2). No fabricated data in the UI; the demo catalogue is loaded only by an explicit CLI command and is labelled as demo data.

## Review Focus

1. Two customers ordering the last unit at the same time → exactly one order succeeds, stock never negative (NFR-027) — test in Task 7 (`test_concurrent_last_unit`).
2. A product that expires or is soft-deleted while in a cart → checkout refuses it (FR-038) — test in Task 7 (`test_checkout_rejects_expired_item`).
3. Direct URL access to another customer's order, prescription file or an admin page → 403 (NFR-012, NFR-013) — tests in Tasks 2, 8, 9.
4. Double submission of approve/reject or status change → second request refused, no double refund or double stock restore (BR-1, FR-056) — tests in Tasks 8 and 9.
5. Price changed after an order is placed → order keeps its unit prices (FR-034) — test in Task 5.

---

## File Structure

```
omsw/
  __init__.py            create_app(config) factory, blueprint registration, CLI commands
  config.py              Config, TestConfig (settings values, upload limits, secret key)
  db.py                  get_db(), close_db(), init_db(), transaction() context manager
  schema.sql             16 tables of ERD-01 (SQLite dialect, MySQL-portable)
  security.py            hash/verify password, password policy, CSRF, AuthGuard decorators, idle time-out
  domain.py              pure rules: bill(), allowed_next(), can_be_cancelled(), order_number()
  repositories/          users.py, products.py, inventory.py, carts.py, orders.py, prescriptions.py, settings.py, audit.py
  services/              accounts.py, catalog.py, cart.py, orders.py, payments.py, prescriptions.py, inventory.py, alerts.py, audit.py
  adapters/              payment_gateway.py (PaymentGateway, SimulatedGateway), notifier.py (Notifier, OutboxNotifier, SmtpNotifier), file_storage.py (EncryptedFileStorage)
  controllers/           auth.py, catalog.py, cart.py, checkout.py, orders.py, admin_products.py, admin_inventory.py, admin_orders.py, admin_prescriptions.py, admin_users.py, profile.py
  templates/             base.html + one folder per controller
  static/                css/omsw.css, vendor/bootstrap-5.3.9/
tests/
  conftest.py            app, client, db, login helpers, outbox fixture
  test_*.py              one file per task
  e2e/test_journeys.py   Playwright browser journeys
.claude/skills/omsw-verify/SKILL.md   project verification skill
```

## Requirement Coverage Matrix

| Requirements | Task | Test file |
|---|---|---|
| FR-082, NFR-030, schema of ERD-01 | 1 | test_schema.py |
| FR-008 – FR-014, NFR-008 – NFR-015 | 2 | test_security.py |
| FR-001 – FR-007, FR-075 – FR-077 | 3 | test_accounts.py |
| FR-018 – FR-025, FR-073 | 4 | test_catalog.py |
| FR-064 – FR-068, FR-074, NFR-033 | 5 | test_admin_products.py |
| FR-069 – FR-072, FR-080, NFR-027 | 6 | test_inventory.py |
| FR-026 – FR-045, FR-078, BR-3, BR-4, BR-8, BR-9 | 7 | test_cart.py, test_checkout.py |
| FR-039, FR-048 – FR-056, FR-079, NFR-016 | 8 | test_prescriptions.py |
| FR-035, FR-046, FR-047, FR-057 – FR-063, FR-079 | 9 | test_orders.py |
| FR-015 – FR-017 | 10 | test_admin_users.py |
| FR-081, NFR-026 | 3, 7 | test_accounts.py, test_checkout.py |
| NFR-021 – NFR-023, NFR-032 (UI) | 11 | e2e/test_journeys.py |
| All (evidence) | 12 | omsw-verify skill run |

---

### Task 1: Application skeleton, schema and settings

**Files:** Create `omsw/__init__.py`, `omsw/config.py`, `omsw/db.py`, `omsw/schema.sql`, `tests/conftest.py`, `tests/test_schema.py`.

**Interfaces — Produces:** `create_app(config_class=Config) -> Flask`; `get_db() -> sqlite3.Connection` (row_factory=sqlite3.Row, `PRAGMA foreign_keys=ON`); `transaction()` context manager (BEGIN IMMEDIATE / COMMIT / ROLLBACK); CLI `flask --app omsw init-db`, `flask --app omsw create-admin`, `flask --app omsw load-demo-catalog`.

- [ ] Step 1: tests — `test_all_erd_tables_exist` (the 16 table names of ERD-01); `test_product_price_must_be_positive` (INSERT price 0 raises `sqlite3.IntegrityError`); `test_stock_cannot_go_negative`; `test_default_settings` (`delivery_fee`=30, `free_delivery_threshold`=500, `default_reorder_level`=10, `max_qty_per_product`=10).
- [ ] Step 2: run `pytest tests/test_schema.py -v` → FAIL (`ModuleNotFoundError: omsw`).
- [ ] Step 3: implement; schema columns exactly as SRS 12.2, CHECK constraints for price > 0, quantity_in_stock ≥ 0, cart quantity 1–10, total = subtotal + delivery_fee.
- [ ] Step 4: run → PASS. Step 5: commit `feat: application skeleton, ERD schema and settings`.

### Task 2: Security and access control

**Files:** Create `omsw/security.py`, `omsw/controllers/auth.py` (login/logout only), `tests/test_security.py`.

**Interfaces — Produces:** `hash_password(pw) -> str`, `verify_password(hash, pw) -> bool`, `password_problems(pw) -> list[str]`, `login_required`, `role_required(role)`, `csrf_token() -> str` (Jinja global), `current_user() -> sqlite3.Row | None`.

- [ ] Tests: `test_password_hash_is_salted` (two hashes of the same password differ, neither contains the password); `test_password_policy`; `test_post_without_csrf_is_rejected` (400); `test_guest_redirected_from_customer_page` (302 to /login); `test_customer_gets_403_on_admin_page`; `test_session_expires_after_30_minutes_idle` (freeze time via `app.config["NOW"]` hook).
- [ ] Run → FAIL; implement; run → PASS; commit `feat: password hashing, CSRF and role-based access guard`.

### Task 3: Accounts — registration, verification, log-in, lock-out, reset, profile

**Files:** Create `omsw/repositories/users.py`, `omsw/services/accounts.py`, `omsw/adapters/notifier.py`, extend `omsw/controllers/auth.py`, create `omsw/controllers/profile.py`, templates `auth/*.html`, `profile/*.html`, `tests/test_accounts.py`.

**Interfaces — Produces:** `AccountService.register(name, email, phone, password) -> int`; `.verify_email(token) -> bool`; `.authenticate(email, password) -> Row` raising `InvalidCredentials | AccountUnavailable`; `.request_password_reset(email)`; `.reset_password(token, new_password)`; `Notifier.send(event: str, to: str, subject: str, body: str)`; `OutboxNotifier.messages: list[dict]`.

- [ ] Tests (TC-01 … TC-12): register creates inactive user + empty cart + verification e-mail; duplicate e-mail refused; invalid fields refused with field errors; verification activates, expired token refused; unverified log-in refused; 5 wrong passwords lock for 15 minutes and send lock-out e-mail, correct password refused while locked, accepted after; reset link works once and expires after 30 minutes; profile update and password change require current password; addresses add/edit/delete/default; e-mail failure does not roll back registration (NFR-026).
- [ ] Run → FAIL; implement; run → PASS; commit `feat: customer accounts, verification, lock-out, password reset and addresses`.

### Task 4: Catalogue browsing, search and product details

**Files:** `omsw/repositories/products.py`, `omsw/services/catalog.py`, `omsw/controllers/catalog.py`, templates `catalog/*.html`, `tests/test_catalog.py`.

**Interfaces — Produces:** `ProductRepository.find_active_by_category(category_id, today)`, `.search_active(keyword, category_id, in_stock_only, today)`, `.find_by_id(pid)`; `is_available(product_row, today) -> bool`.

- [ ] Tests (TC-15 … TC-19): category list; products show price, availability and Rx badge; empty-category message; expired and inactive products hidden from list, search and direct URL (404 page "Product not available"); search by name, manufacturer, category name; filters; "No products found" with category suggestions; SQL-like input treated as text (TC-61).
- [ ] Run → FAIL; implement; run → PASS; commit `feat: catalogue browsing, search and product details`.

### Task 5: Admin products, categories and audit log

**Files:** `omsw/services/audit.py`, `omsw/repositories/audit.py`, `omsw/controllers/admin_products.py`, templates `admin/products/*.html`, `tests/test_admin_products.py`.

- [ ] Tests (TC-45 … TC-48, TC-51, TC-26): create product with inventory row; validation (price ≤ 0, past expiry, empty name, negative stock) → errors, nothing saved; edit; soft delete hides product but past order lines keep it and its unit price; categories unique, non-empty category cannot be removed; every create/update/delete writes an audit row with admin, entity, action, old and new values.
- [ ] Run → FAIL; implement; run → PASS; commit `feat: admin product and category management with audit log`.

### Task 6: Inventory, restocking and low-stock alerts (Observer)

**Files:** `omsw/repositories/inventory.py`, `omsw/services/inventory.py`, `omsw/services/alerts.py`, `omsw/controllers/admin_inventory.py`, templates, `tests/test_inventory.py`.

**Interfaces — Produces:** `InventoryService.reduce_stock(conn, items, user_id)`, `.restore_stock(conn, items, user_id)`, `.restock(product_id, qty, admin_id) -> int`; `StockObserver.on_low_stock(conn, product_id, qty)`; `StockAlertService` implements it.

- [ ] Tests (TC-49, TC-50, TC-60): restock 0 refused; restock adds and resolves the open alert only when stock > reorder level; reduction to ≤ reorder level creates exactly one open alert and one admin e-mail; reduction below zero raises `InsufficientStock` and changes nothing; inventory list highlights low rows.
- [ ] Run → FAIL; implement; run → PASS; commit `feat: inventory, restocking and low-stock alerts`.

### Task 7: Cart, billing, checkout and payment

**Files:** `omsw/domain.py`, `omsw/repositories/carts.py`, `omsw/repositories/orders.py`, `omsw/services/cart.py`, `omsw/services/orders.py` (placement), `omsw/services/payments.py`, `omsw/adapters/payment_gateway.py`, `omsw/controllers/cart.py`, `omsw/controllers/checkout.py`, templates, `tests/test_cart.py`, `tests/test_checkout.py`.

**Interfaces — Produces:** `bill(lines, settings) -> Bill(subtotal, delivery_fee, total)` using `Decimal`; `CartService.add_item(customer_id, product_id, qty)` raising `QuantityExceeded(available)`; `OrderService.place_order(customer_id, address_id, method, card_number=None, rx_key=None) -> Row` raising `ItemsUnavailable`, `PrescriptionRequired`, `PaymentDeclined`; `PaymentGateway.authorize(amount, order_ref) -> AuthResult(approved, transaction_ref)`, `.refund(transaction_ref) -> bool`.

- [ ] Tests (TC-20 … TC-33, TC-52, TC-60): guest add-to-cart redirects to log-in then back; merge lines; quantity above stock or 10 refused with available quantity; bill 2×120 + 1×45 → 285 + 30 = 315; 500 → free delivery; settings change applies; checkout with empty cart refused; COD order → PENDING, unique `OMS-YYYY-nnnnnn`, stock reduced, cart emptied, confirmation e-mail with invoice, no payment row; card approved → payment PAID with reference, no card number in DB or logs; card declined → no order, cart and stock unchanged; Rx item without upload → refused; expired/deleted item at checkout → refused; concurrent last unit → one order; SMTP failure → order still created.
- [ ] Run → FAIL; implement; run → PASS; commit `feat: cart, billing, checkout and simulated card payment`.

### Task 8: Prescriptions — upload and pharmacist verification

**Files:** `omsw/adapters/file_storage.py`, `omsw/repositories/prescriptions.py`, `omsw/services/prescriptions.py`, `omsw/controllers/admin_prescriptions.py`, upload route in `checkout.py`, templates, `tests/test_prescriptions.py`.

- [ ] Tests (TC-30, TC-36 … TC-40): disallowed type or > 5 MB refused; stored file is encrypted (bytes on disk differ from upload) and decrypts; Rx order created as AWAITING_RX with PENDING prescription; only owner and admin can fetch the file; approve → APPROVED, reviewer and time, order CONFIRMED, history, e-mail; reject without reason refused; reject → REJECTED, order CANCELLED, stock restored, card refunded, e-mail with reason; second decision refused; admin cannot set AWAITING_RX order to CONFIRMED or SHIPPED via status change.
- [ ] Run → FAIL; implement; run → PASS; commit `feat: prescription upload and pharmacist verification`.

### Task 9: Order tracking, cancellation, admin processing and invoice

**Files:** `omsw/services/orders.py` (status, cancel), `omsw/controllers/orders.py`, `omsw/controllers/admin_orders.py`, templates, `tests/test_orders.py`.

- [ ] Tests (TC-27, TC-34, TC-35, TC-41 … TC-44, TC-55): my orders newest first, empty state; details with timeline; another customer's order → 403; cancel allowed for PENDING/AWAITING_RX/CONFIRMED, refused for SHIPPED; cancel restores stock and refunds card; admin filters by status, date range and customer; transitions only PENDING→CONFIRMED→SHIPPED→DELIVERED; each change recorded with admin and time and e-mailed; DELIVERED COD order records payment PAID; invoice page shows frozen prices.
- [ ] Run → FAIL; implement; run → PASS; commit `feat: order tracking, cancellation, admin processing and invoices`.

### Task 10: Admin user management

**Files:** `omsw/controllers/admin_users.py`, templates, `tests/test_admin_users.py`.

- [ ] Tests (TC-13, TC-14): list with name, e-mail, phone, registration date, number of orders, status; search; details with order history; deactivate blocks log-in, reactivate restores it.
- [ ] Run → FAIL; implement; run → PASS; commit `feat: admin user management`.

### Task 11: Design system, UI pass and browser journeys

**Files:** `omsw/static/css/omsw.css`, all templates, `tests/e2e/test_journeys.py`.

Apply skills: frontend-design-anchors (one anchor, token fidelity, content discipline), ui-ux-pro-max (accessibility and UX checks), impeccable (critique). Bootstrap 5.3.9 customised through CSS variables only.

- [ ] Playwright tests with Chrome (`executable_path` of the installed Chrome, headless): guest browses → registers → verifies (link from outbox) → adds to cart → checks out with COD; Rx order → admin approves → customer sees CONFIRMED; admin restocks a low product; 360 px viewport shows no horizontal scroll on home, product, cart, checkout (NFR-032); every form field has a label (NFR-022).
- [ ] Run → FAIL; implement; run → PASS; commit `feat: design system and end-to-end browser journeys`.

### Task 12: Project verification skill and documentation

**Files:** `.claude/skills/omsw-verify/SKILL.md`, `CLAUDE.md`, `README.md` (run instructions), `docs/verification/REQUIREMENTS_CHECKLIST.md`.

- [ ] Write the skill (run unit/integration suite, E2E suite, map test IDs to FR/NFR, report evidence per requirement); run it; record results in the checklist; commit `docs: verification skill, CLAUDE.md and requirement checklist`.

## Self-review

- Spec coverage: every FR group appears in the matrix; NFR-001/003/024/025 (load, availability, backups) are operational and verified outside the test suite — listed as not automated in the checklist.
- Type consistency: `place_order`, `reduce_stock`, `restore_stock`, `bill`, `allowed_next` names are used identically in Tasks 6, 7, 8, 9.
