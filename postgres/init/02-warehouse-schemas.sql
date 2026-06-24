-- ============================================================
-- Khởi tạo schemas trong database "warehouse"
-- ============================================================
-- Chia warehouse thành 3 tầng (medallion architecture):
--   raw:        Bronze layer - data thô từ source
--   staging:    Silver layer - data đã clean (dbt tạo)
--   marts:      Gold layer - data sẵn cho dashboard (dbt tạo)
-- ============================================================

\c warehouse;

CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS staging;
CREATE SCHEMA IF NOT EXISTS marts;
CREATE SCHEMA IF NOT EXISTS metadata;

-- ============================================================
-- Bảng raw — Mô phỏng data từ source systems
-- ============================================================

CREATE TABLE IF NOT EXISTS raw.raw_users (
    user_id      INTEGER PRIMARY KEY,
    email        VARCHAR(255),
    full_name    VARCHAR(255),
    phone        VARCHAR(20),
    country      VARCHAR(50),
    tier         VARCHAR(20),       -- bronze, silver, gold, platinum
    created_at   TIMESTAMP,
    updated_at   TIMESTAMP,
    ingested_at  TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS raw.raw_products (
    product_id   INTEGER PRIMARY KEY,
    name         VARCHAR(255),
    category     VARCHAR(100),
    price        NUMERIC(12, 2),
    stock        INTEGER,
    created_at   TIMESTAMP,
    updated_at   TIMESTAMP,
    ingested_at  TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS raw.raw_orders (
    order_id      INTEGER PRIMARY KEY,
    user_id       INTEGER,
    product_id    INTEGER,
    quantity      INTEGER,
    amount        NUMERIC(12, 2),
    status        VARCHAR(20),      -- pending, paid, shipped, delivered, cancelled
    payment_method VARCHAR(30),
    created_at    TIMESTAMP,
    updated_at    TIMESTAMP,
    ingested_at   TIMESTAMP DEFAULT NOW()
);

-- ============================================================
-- Bảng metadata — Lưu kết quả monitoring
-- ============================================================

CREATE TABLE IF NOT EXISTS metadata.pipeline_runs (
    run_id        SERIAL PRIMARY KEY,
    pipeline_name VARCHAR(100),
    status        VARCHAR(20),
    started_at    TIMESTAMP,
    ended_at      TIMESTAMP,
    rows_processed INTEGER,
    error_message TEXT
);

CREATE TABLE IF NOT EXISTS metadata.quality_check_results (
    check_id      SERIAL PRIMARY KEY,
    table_name    VARCHAR(100),
    check_name    VARCHAR(255),
    status        VARCHAR(20),       -- pass, warn, fail
    expected      TEXT,
    actual        TEXT,
    checked_at    TIMESTAMP DEFAULT NOW()
);

-- ============================================================
-- Indexes để tăng tốc query
-- ============================================================

CREATE INDEX IF NOT EXISTS idx_orders_user_id ON raw.raw_orders(user_id);
CREATE INDEX IF NOT EXISTS idx_orders_created_at ON raw.raw_orders(created_at);
CREATE INDEX IF NOT EXISTS idx_orders_status ON raw.raw_orders(status);

GRANT ALL ON ALL TABLES IN SCHEMA raw TO postgres;
GRANT ALL ON ALL TABLES IN SCHEMA staging TO postgres;
GRANT ALL ON ALL TABLES IN SCHEMA marts TO postgres;
GRANT ALL ON ALL TABLES IN SCHEMA metadata TO postgres;
