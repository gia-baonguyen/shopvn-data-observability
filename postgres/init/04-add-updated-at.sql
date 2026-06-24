-- ============================================================
-- Migration: Add updated_at column to warehouse raw tables
-- ============================================================
-- Idempotent (IF NOT EXISTS). Tự động chạy lần đầu init volume.
-- Cho deployments hiện hữu (volume đã có sẵn) chạy thủ công:
--   docker exec shopvn-postgres psql -U postgres -d warehouse \
--     -f /docker-entrypoint-initdb.d/04-add-updated-at.sql
-- ============================================================

\c warehouse;

ALTER TABLE raw.raw_users    ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP;
ALTER TABLE raw.raw_products ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP;
ALTER TABLE raw.raw_orders   ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP;

CREATE INDEX IF NOT EXISTS idx_users_updated_at    ON raw.raw_users(updated_at);
CREATE INDEX IF NOT EXISTS idx_products_updated_at ON raw.raw_products(updated_at);
CREATE INDEX IF NOT EXISTS idx_orders_updated_at   ON raw.raw_orders(updated_at);
