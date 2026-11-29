# OMSW — HTTP interface (routes)

OMSW is a server-rendered web application: each route returns an HTML page or redirects after a form POST (Post/Redirect/Get). There is no separate JSON API; the routes below are the complete interface between the browser and the back end. Generated from `omsw/controllers/*.py` by `scripts/make_docs.py`.

Common rules for every route:

- **POST** forms must carry the CSRF token (`security.csrf_token`); a missing or wrong token returns 400.
- **Access**: *Customer* and *Admin* routes are guarded by `security.role_required`; a guest is redirected to `/login?next=…`; a user with the wrong role gets 403. Another customer's record returns **404** (NFR-013).
- Sessions end after 30 minutes without activity (FR-013).
- Errors render `errors/error.html` with the status code (400, 403, 404, 405, 413, 500).


## Customer account — `omsw/controllers/account.py`

| Method | URL | Access | Function | What it does | Requirements |
|---|---|---|---|---|---|
| GET, POST | `/account` | Customer | `profile` | Profile page: name and phone, addresses, password change | FR-005, FR-006 |
| POST | `/account/password` | Customer | `change_password` | Changes the password after checking the current one | FR-005 |
| POST | `/account/addresses` | Customer | `add_address` | Adds a delivery address | FR-006 |
| GET, POST | `/account/addresses/<int:address_id>` | Customer | `edit_address` | Edits one of the customer's own addresses (404 for others) | FR-006, NFR-013 |
| POST | `/account/addresses/<int:address_id>/default` | Customer | `default_address` | Marks an address as the default | FR-006 |
| POST | `/account/addresses/<int:address_id>/delete` | Customer | `delete_address` | Deletes one of the customer's own addresses | FR-006 |
| POST | `/account/remove` | Customer | `remove` | Removes the customer's personal data after the password is confirmed (refused while orders are open); order records are kept | FR-005 |

## Product pictures — `omsw/controllers/admin.py`

| Method | URL | Access | Function | What it does | Requirements |
|---|---|---|---|---|---|
| GET | `/media/products/<name>` | Public | `product_image` | Serves an uploaded product picture | FR-019 |

## Admin: dashboard, products, categories, audit — `omsw/controllers/admin.py`

| Method | URL | Access | Function | What it does | Requirements |
|---|---|---|---|---|---|
| GET | `/admin` | Admin | `dashboard` | Admin dashboard: prescriptions to review, orders to confirm/ship, low-stock alerts, latest orders | FR-009, FR-052, FR-057, FR-072 |
| GET | `/admin/products` | Admin | `products` | Product list including hidden products | FR-064 … FR-067 |
| GET, POST | `/admin/products/new` | Admin | `new_product` | Adds a product with picture, stock, reorder level and expiry date | FR-064, FR-065, FR-074 |
| GET, POST | `/admin/products/<int:product_id>/edit` | Admin | `edit_product` | Edits a product (price changes affect new orders only) | FR-066, FR-065, FR-074 |
| POST | `/admin/products/<int:product_id>/delete` | Admin | `delete_product` | Hides a product after confirmation | FR-067, FR-074 |
| POST | `/admin/products/<int:product_id>/restore` | Admin | `restore_product` | Shows a hidden product again | FR-067, FR-074 |
| GET, POST | `/admin/categories` | Admin | `categories` | Lists and adds categories (unique names) | FR-068 |
| POST | `/admin/categories/<int:category_id>` | Admin | `rename_category` | Renames a category | FR-068 |
| POST | `/admin/categories/<int:category_id>/delete` | Admin | `delete_category` | Removes an empty category | FR-068 |
| GET | `/admin/audit` | Admin | `audit_log` | Audit log of product, stock, order and account changes | FR-074 |

## Admin: inventory — `omsw/controllers/admin_inventory.py`

| Method | URL | Access | Function | What it does | Requirements |
|---|---|---|---|---|---|
| GET | `/admin/inventory` | Admin | `inventory` | Stock, reorder level, expiry and alerts for every product | FR-069, FR-072, FR-073 |
| POST | `/admin/inventory/<int:product_id>/restock` | Admin | `restock` | Adds a received quantity; resolves the alert above the reorder level | FR-070, FR-072 |

## Admin: orders and prescriptions — `omsw/controllers/admin_orders.py`

| Method | URL | Access | Function | What it does | Requirements |
|---|---|---|---|---|---|
| GET | `/admin/orders` | Admin | `orders` | All orders, newest first, filter by status | FR-057 |
| GET | `/admin/orders/<int:order_id>` | Admin | `order_detail` | Full order details with history and allowed next statuses | FR-058, FR-060 |
| POST | `/admin/orders/<int:order_id>/status` | Admin | `change_status` | Moves an order along PENDING → CONFIRMED → SHIPPED → DELIVERED | FR-059, FR-060, FR-079, BR-1 |
| POST | `/admin/orders/<int:order_id>/cancel` | Admin | `cancel` | Admin cancellation with reason; refund and stock restore | FR-047, FR-059, FR-071 |
| GET | `/admin/prescriptions` | Admin | `prescriptions` | Queue of prescriptions waiting for review | FR-052, FR-053 |
| POST | `/admin/prescriptions/<int:order_id>/approve` | Admin | `approve` | Approves the prescription; the order leaves AWAITING_RX | FR-054, FR-056, BR-1 |
| POST | `/admin/prescriptions/<int:order_id>/reject` | Admin | `reject` | Rejects with a mandatory reason; cancels, refunds and restores stock | FR-055 |

## Admin: users and settings — `omsw/controllers/admin_users.py`

| Method | URL | Access | Function | What it does | Requirements |
|---|---|---|---|---|---|
| GET | `/admin/users` | Admin | `users` | Registered users with search | FR-015 |
| GET | `/admin/users/<int:user_id>` | Admin | `user_detail` | One user with details and orders | FR-016 |
| POST | `/admin/users/<int:user_id>/active` | Admin | `set_active` | Activates or deactivates an account | FR-017 |
| GET, POST | `/admin/settings` | Admin | `settings` | Business values: delivery fee, free-delivery threshold, reorder level, maximum quantity | FR-082 |

## Accounts and access — `omsw/controllers/auth.py`

| Method | URL | Access | Function | What it does | Requirements |
|---|---|---|---|---|---|
| GET, POST | `/register` | Public | `register` | Registration form; creates an inactive account and e-mails a verification link | FR-001, FR-002, FR-003, FR-075 |
| GET | `/verify/<token>` | Public | `verify` | Activates the account when the e-mailed token is valid and not expired | FR-004 |
| GET, POST | `/verify/resend` | Public | `resend_verification` | Sends a new verification link | FR-004, FR-075 |
| GET, POST | `/login` | Public | `login` | Log-in form; refuses unverified, deactivated and locked accounts; locks after 5 failures | FR-007, FR-008, FR-009, FR-011, FR-077 |
| POST | `/logout` | Public | `logout` | Ends the session immediately (POST with CSRF token) | FR-014 |
| GET, POST | `/forgot-password` | Public | `forgot_password` | Requests a password-reset e-mail (same answer whether or not the e-mail exists) | FR-012, FR-076 |
| GET, POST | `/reset/<token>` | Public | `reset_password` | Sets a new password with a valid, unexpired reset token | FR-012 |

## Cart and bill — `omsw/controllers/cart.py`

| Method | URL | Access | Function | What it does | Requirements |
|---|---|---|---|---|---|
| GET | `/cart` | Customer | `view` | Cart with line subtotals, delivery fee and grand total (BR-3) | FR-028, FR-030, FR-031, FR-032, FR-033 |
| POST | `/cart/add/<int:product_id>` | Public | `add` | Adds a product; guests are sent to log in and returned afterwards | FR-026, FR-027, FR-029 |
| POST | `/cart/update/<int:product_id>` | Customer | `update` | Changes a line quantity (limited by stock and the maximum per product) | FR-028, FR-029 |
| POST | `/cart/remove/<int:product_id>` | Customer | `remove` | Removes a cart line | FR-028 |

## Catalogue and search — `omsw/controllers/catalog.py`

| Method | URL | Access | Function | What it does | Requirements |
|---|---|---|---|---|---|
| GET | `/` | Public | `home` | Storefront: categories, search box, delivery terms read from settings | FR-018, FR-032 |
| GET | `/favicon.ico` | Public | `favicon` | Serves the site icon | — |
| GET | `/category/<int:category_id>` | Public | `category` | Products of one category (active, not expired); empty-state message | FR-018, FR-019, FR-021, FR-022 |
| GET | `/search` | Public | `search` | Keyword search with category and in-stock filters; empty-state suggestions | FR-023, FR-024, FR-025 |
| GET | `/product/<int:product_id>` | Public | `product` | Product details with availability and the Rx badge | FR-020, FR-021 |

## Checkout, payment and prescription upload — `omsw/controllers/checkout.py`

| Method | URL | Access | Function | What it does | Requirements |
|---|---|---|---|---|---|
| GET, POST | `/checkout` | Customer | `checkout` | Checkout: address, payment method (card in test mode or cash on delivery), prescription upload; places the order in one transaction | FR-036 … FR-046, FR-048, FR-049 |
| GET | `/checkout/done/<int:order_id>` | Customer | `done` | Confirmation page with the order number | FR-042 |

## Customer orders — `omsw/controllers/orders.py`

| Method | URL | Access | Function | What it does | Requirements |
|---|---|---|---|---|---|
| GET | `/orders` | Customer | `my_orders` | The customer's own orders, newest first | FR-061 |
| GET | `/orders/<int:order_id>` | Customer | `order_detail` | Order details, status timeline, prescription status (404 for other customers' orders) | FR-051, FR-062, NFR-013 |
| GET | `/orders/<int:order_id>/invoice` | Logged-in user | `invoice` | Printable invoice | FR-035 |
| POST | `/orders/<int:order_id>/cancel` | Customer | `cancel` | Customer cancellation (PENDING, AWAITING_RX, CONFIRMED); refund and stock restore | FR-063, FR-047, FR-071 |
| GET | `/prescriptions/<int:prescription_id>/file` | Logged-in user | `prescription_file` | Streams the decrypted prescription to its owner only | FR-050, NFR-013 |

## Command-line interface (`omsw/cli.py`)

| Command | What it does |
|---|---|
| `flask --app omsw init-db` | Creates the tables and default settings (safe to re-run) |
| `flask --app omsw create-admin` | Creates the pharmacist/admin account (prompts for the password) |
| `flask --app omsw seed-demo` | Fills an empty catalogue with fictional categories and products (no accounts) |
| `flask --app omsw backup-db PATH` | Online backup of the database (NFR-025) |
| `flask --app omsw run --debug` | Starts the development server on http://127.0.0.1:5000 |
