-- ============================================================
-- MySQL OLTP schema cho ShopVN app (source of truth)
-- ============================================================
-- Validation layer 1: Database constraints
--   - NOT NULL
--   - CHECK (business rules)
--   - FOREIGN KEY (referential integrity)
--   - UNIQUE
-- ============================================================

USE shopvn_app;

-- ============================================================
-- Bảng users
-- ============================================================
CREATE TABLE IF NOT EXISTS users (
    user_id     INT AUTO_INCREMENT PRIMARY KEY,
    email       VARCHAR(255) NOT NULL UNIQUE,
    full_name   VARCHAR(255) NOT NULL,
    phone       VARCHAR(15),
    country     CHAR(2)      NOT NULL,
    tier        VARCHAR(10)  NOT NULL DEFAULT 'bronze',
    created_at  TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at  TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    -- Constraints
    CONSTRAINT chk_users_country CHECK (country IN ('VN','TH','SG','MY','ID','PH')),
    CONSTRAINT chk_users_tier    CHECK (tier IN ('bronze','silver','gold','platinum')),
    CONSTRAINT chk_users_email   CHECK (email LIKE '%@%.%')
) ENGINE=InnoDB;

CREATE INDEX idx_users_tier    ON users(tier);
CREATE INDEX idx_users_country ON users(country);

-- ============================================================
-- Bảng products
-- ============================================================
CREATE TABLE IF NOT EXISTS products (
    product_id  INT AUTO_INCREMENT PRIMARY KEY,
    name        VARCHAR(255) NOT NULL,
    category    VARCHAR(50)  NOT NULL,
    price       DECIMAL(12,2) NOT NULL,
    stock       INT          NOT NULL DEFAULT 0,
    created_at  TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at  TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    -- Constraints
    CONSTRAINT chk_products_price CHECK (price > 0),
    CONSTRAINT chk_products_stock CHECK (stock >= 0)
) ENGINE=InnoDB;

CREATE INDEX idx_products_category ON products(category);

-- ============================================================
-- Bảng orders
-- ============================================================
CREATE TABLE IF NOT EXISTS orders (
    order_id       INT AUTO_INCREMENT PRIMARY KEY,
    user_id        INT          NOT NULL,
    product_id     INT          NOT NULL,
    quantity       INT          NOT NULL,
    amount         DECIMAL(12,2) NOT NULL,
    status         VARCHAR(20)  NOT NULL DEFAULT 'pending',
    payment_method VARCHAR(20)  NOT NULL,
    created_at     TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at     TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    -- FKs
    CONSTRAINT fk_orders_user    FOREIGN KEY (user_id)    REFERENCES users(user_id),
    CONSTRAINT fk_orders_product FOREIGN KEY (product_id) REFERENCES products(product_id),
    -- Business rules
    CONSTRAINT chk_orders_quantity CHECK (quantity > 0),
    CONSTRAINT chk_orders_amount   CHECK (amount > 0),
    CONSTRAINT chk_orders_status   CHECK (status IN
                                          ('pending','paid','shipped','delivered','cancelled')),
    CONSTRAINT chk_orders_payment  CHECK (payment_method IN
                                          ('cod','momo','zalopay','credit_card','bank_transfer'))
) ENGINE=InnoDB;

CREATE INDEX idx_orders_user_id    ON orders(user_id);
CREATE INDEX idx_orders_product_id ON orders(product_id);
CREATE INDEX idx_orders_created_at ON orders(created_at);
CREATE INDEX idx_orders_status     ON orders(status);

-- ============================================================
-- Bảng oltp_dlq — Dead Letter Queue cho rejected INSERTs
-- ============================================================
-- App-side validation reject sẽ log vào đây (audit trail)
-- ============================================================
CREATE TABLE IF NOT EXISTS oltp_dlq (
    dlq_id        INT AUTO_INCREMENT PRIMARY KEY,
    table_name    VARCHAR(50)  NOT NULL,
    payload       JSON         NOT NULL,
    error_reason  TEXT         NOT NULL,
    rejected_at   TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- ============================================================
-- Grant cho app user (Faker producer dùng)
-- ============================================================
GRANT SELECT, INSERT, UPDATE, DELETE ON shopvn_app.* TO 'app'@'%';
FLUSH PRIVILEGES;
