-- ============================================================
-- Backfill: set updated_at = created_at cho rows cũ
-- ============================================================
-- One-shot, chỉ chạy 1 lần sau khi apply migration 04-add-updated-at.sql.
-- Lý do dùng created_at làm fallback:
--   MySQL: updated_at DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
--   → row chưa update bao giờ thì updated_at == created_at (lower bound đúng).
-- Cách chạy:
--   docker cp scripts/backfill_updated_at.sql shopvn-postgres:/tmp/
--   docker exec shopvn-postgres psql -U postgres -f /tmp/backfill_updated_at.sql
-- ============================================================

\c warehouse;

UPDATE raw.raw_users    SET updated_at = created_at WHERE updated_at IS NULL;
UPDATE raw.raw_products SET updated_at = created_at WHERE updated_at IS NULL;
UPDATE raw.raw_orders   SET updated_at = created_at WHERE updated_at IS NULL;

SELECT 'raw_users'    AS table_name, COUNT(*) AS total_rows, COUNT(updated_at) AS with_updated_at FROM raw.raw_users
UNION ALL
SELECT 'raw_products', COUNT(*), COUNT(updated_at) FROM raw.raw_products
UNION ALL
SELECT 'raw_orders',   COUNT(*), COUNT(updated_at) FROM raw.raw_orders;
