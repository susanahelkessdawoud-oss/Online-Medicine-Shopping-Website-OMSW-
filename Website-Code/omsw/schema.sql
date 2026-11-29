-- OMSW database schema (ERD-01, SRS v2.0 Section 12). SQLite dialect; types and constraints map directly to MySQL 8.
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    user_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name          VARCHAR(100) NOT NULL,
    email              VARCHAR(120) NOT NULL UNIQUE,
    password_hash      VARCHAR(255) NOT NULL,
    phone              VARCHAR(20),
    role               VARCHAR(10)  NOT NULL DEFAULT 'CUSTOMER' CHECK (role IN ('CUSTOMER', 'ADMIN')),
    is_active          BOOLEAN      NOT NULL DEFAULT 0,
    failed_login_count INTEGER      NOT NULL DEFAULT 0,
    locked_until       DATETIME,
    created_at         DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS auth_tokens (
    token_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    token_hash VARCHAR(255) NOT NULL,
    token_type VARCHAR(20)  NOT NULL CHECK (token_type IN ('EMAIL_VERIFICATION', 'PASSWORD_RESET')),
    expires_at DATETIME NOT NULL,
    used_at    DATETIME,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS addresses (
    address_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    street     VARCHAR(150) NOT NULL,
    city       VARCHAR(60)  NOT NULL,
    phone      VARCHAR(20),
    is_default BOOLEAN NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS categories (
    category_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name        VARCHAR(80) NOT NULL UNIQUE,
    description VARCHAR(255)
);

CREATE TABLE IF NOT EXISTS products (
    product_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    category_id           INTEGER NOT NULL REFERENCES categories(category_id),
    name                  VARCHAR(150) NOT NULL,
    manufacturer          VARCHAR(100),
    description           TEXT,
    price                 DECIMAL(10,2) NOT NULL CHECK (price > 0),
    dosage_form           VARCHAR(40),
    requires_prescription BOOLEAN NOT NULL DEFAULT 0,
    image_url             VARCHAR(255),
    is_active             BOOLEAN NOT NULL DEFAULT 1
);
CREATE INDEX IF NOT EXISTS idx_products_name ON products(name);
CREATE INDEX IF NOT EXISTS idx_products_manufacturer ON products(manufacturer);

CREATE TABLE IF NOT EXISTS inventory (
    inventory_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id        INTEGER NOT NULL UNIQUE REFERENCES products(product_id),
    quantity_in_stock INTEGER NOT NULL CHECK (quantity_in_stock >= 0),
    reorder_level     INTEGER NOT NULL DEFAULT 10 CHECK (reorder_level >= 0),
    expiry_date       DATE,
    updated_at        DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS stock_alerts (
    alert_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id   INTEGER NOT NULL REFERENCES products(product_id),
    qty_at_alert INTEGER NOT NULL,
    created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    is_resolved  BOOLEAN NOT NULL DEFAULT 0,
    resolved_at  DATETIME
);

CREATE TABLE IF NOT EXISTS carts (
    cart_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL UNIQUE REFERENCES users(user_id) ON DELETE CASCADE,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS cart_items (
    cart_item_id INTEGER PRIMARY KEY AUTOINCREMENT,
    cart_id      INTEGER NOT NULL REFERENCES carts(cart_id) ON DELETE CASCADE,
    product_id   INTEGER NOT NULL REFERENCES products(product_id),
    quantity     INTEGER NOT NULL CHECK (quantity BETWEEN 1 AND 10),
    UNIQUE (cart_id, product_id)
);

CREATE TABLE IF NOT EXISTS orders (
    order_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    order_number     VARCHAR(20) NOT NULL UNIQUE,
    user_id          INTEGER NOT NULL REFERENCES users(user_id),
    order_date       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status           VARCHAR(12) NOT NULL DEFAULT 'PENDING'
                     CHECK (status IN ('PENDING', 'AWAITING_RX', 'CONFIRMED', 'SHIPPED', 'DELIVERED', 'CANCELLED')),
    payment_method   VARCHAR(20) NOT NULL CHECK (payment_method IN ('CARD', 'CASH_ON_DELIVERY')),
    shipping_address VARCHAR(255) NOT NULL,
    shipping_phone   VARCHAR(20),
    subtotal         DECIMAL(10,2) NOT NULL,
    delivery_fee     DECIMAL(8,2)  NOT NULL,
    total_amount     DECIMAL(10,2) NOT NULL,
    CHECK (ROUND(total_amount, 2) = ROUND(subtotal + delivery_fee, 2))
);
CREATE INDEX IF NOT EXISTS idx_orders_user ON orders(user_id);

CREATE TABLE IF NOT EXISTS order_items (
    order_item_id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id      INTEGER NOT NULL REFERENCES orders(order_id) ON DELETE CASCADE,
    product_id    INTEGER NOT NULL REFERENCES products(product_id),
    quantity      INTEGER NOT NULL CHECK (quantity > 0),
    unit_price    DECIMAL(10,2) NOT NULL
);

CREATE TABLE IF NOT EXISTS order_status_history (
    history_id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id   INTEGER NOT NULL REFERENCES orders(order_id),
    status     VARCHAR(12) NOT NULL,
    changed_by INTEGER REFERENCES users(user_id),
    changed_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    note       VARCHAR(255)
);

CREATE TABLE IF NOT EXISTS payments (
    payment_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id        INTEGER NOT NULL UNIQUE REFERENCES orders(order_id),
    amount          DECIMAL(10,2) NOT NULL CHECK (amount > 0),
    method          VARCHAR(20) NOT NULL CHECK (method IN ('CARD', 'CASH_ON_DELIVERY')),
    status          VARCHAR(10) NOT NULL CHECK (status IN ('PENDING', 'PAID', 'FAILED', 'REFUNDED')),
    transaction_ref VARCHAR(64),
    paid_at         DATETIME
);

CREATE TABLE IF NOT EXISTS prescriptions (
    prescription_id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id        INTEGER NOT NULL UNIQUE REFERENCES orders(order_id),
    user_id         INTEGER NOT NULL REFERENCES users(user_id),
    file_url        VARCHAR(255) NOT NULL,
    original_name   VARCHAR(255),
    content_type    VARCHAR(100),
    uploaded_at     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status          VARCHAR(10) NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED')),
    reviewed_by     INTEGER REFERENCES users(user_id),
    reviewed_at     DATETIME,
    review_note     VARCHAR(255),
    CHECK (status <> 'REJECTED' OR (review_note IS NOT NULL AND TRIM(review_note) <> ''))
);

CREATE TABLE IF NOT EXISTS audit_logs (
    log_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER REFERENCES users(user_id),
    entity_type VARCHAR(40) NOT NULL,
    entity_id   INTEGER,
    action      VARCHAR(40) NOT NULL,
    old_value   TEXT,
    new_value   TEXT,
    created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS settings (
    setting_key   VARCHAR(50) PRIMARY KEY,
    setting_value VARCHAR(100) NOT NULL,
    description   VARCHAR(255),
    updated_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT OR IGNORE INTO settings (setting_key, setting_value, description) VALUES
    ('delivery_fee', '30', 'Delivery fee in EGP (BR-3)'),
    ('free_delivery_threshold', '500', 'Subtotal in EGP from which delivery is free (BR-3)'),
    ('default_reorder_level', '10', 'Default low-stock level for new products (BR-5)'),
    ('max_qty_per_product', '10', 'Maximum units of one product per order (BR-4)');
