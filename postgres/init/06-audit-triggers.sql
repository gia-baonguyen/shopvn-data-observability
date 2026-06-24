-- ============================================================
-- Audit Triggers — Track writes (INSERT/UPDATE/DELETE) trên PII tables
-- ============================================================
-- PostgreSQL không hỗ trợ SELECT triggers native.
-- 2 cách audit reads:
--   1. pgaudit extension (best practice, cần custom image)
--   2. SECURITY DEFINER function — caller phải dùng audit.read_user_pii() để query
-- Sprint 1 implement cách 2 (đơn giản, demo được).
--
-- Idempotent. Cho deployments hiện hữu chạy thủ công:
--   docker cp postgres/init/06-audit-triggers.sql shopvn-postgres:/tmp/
--   docker exec shopvn-postgres psql -U postgres -f /tmp/06-audit-triggers.sql
-- ============================================================

\c warehouse;

-- ============================================================
-- 1. Trigger function — log writes
-- ============================================================
CREATE OR REPLACE FUNCTION audit.log_pii_write() RETURNS trigger AS $$
DECLARE
    pii_cols TEXT[];
    max_class TEXT;
    row_cnt BIGINT;
BEGIN
    -- Tìm PII columns của table này từ registry
    SELECT array_agg(column_name), MAX(classification)
      INTO pii_cols, max_class
      FROM audit.pii_columns_registry
     WHERE schema_name = TG_TABLE_SCHEMA AND table_name = TG_TABLE_NAME;

    -- Nếu không có PII column nào registered → skip
    IF pii_cols IS NULL THEN
        RETURN COALESCE(NEW, OLD);
    END IF;

    -- Count rows (best-effort, chỉ 1 row mỗi trigger invocation row-level)
    row_cnt := 1;

    INSERT INTO audit.access_log(
        db_user, application, client_addr,
        schema_name, table_name, operation,
        pii_columns, row_count, classification,
        query_excerpt
    ) VALUES (
        session_user,
        current_setting('application_name', true),
        inet_client_addr(),
        TG_TABLE_SCHEMA,
        TG_TABLE_NAME,
        TG_OP,
        pii_cols,
        row_cnt,
        max_class,
        LEFT(current_query(), 500)
    );

    RETURN COALESCE(NEW, OLD);
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;


-- ============================================================
-- 2. Attach trigger tới raw_users (and other PII tables in future)
-- ============================================================
-- DROP first để idempotent (CREATE TRIGGER không hỗ trợ IF NOT EXISTS pre-PG14)
DROP TRIGGER IF EXISTS trg_audit_raw_users_write ON raw.raw_users;
CREATE TRIGGER trg_audit_raw_users_write
    AFTER INSERT OR UPDATE OR DELETE ON raw.raw_users
    FOR EACH ROW EXECUTE FUNCTION audit.log_pii_write();


-- ============================================================
-- 3. Read-audit function — caller PHẢI dùng để query PII
-- ============================================================
-- Vd: SELECT * FROM audit.read_user_pii(123);
-- Function tự log access vào audit.access_log.
CREATE OR REPLACE FUNCTION audit.read_user_pii(p_user_id INTEGER)
RETURNS TABLE (
    user_id    INTEGER,
    email      VARCHAR(255),
    full_name  VARCHAR(255),
    phone      VARCHAR(20),
    country    VARCHAR(50),
    tier       VARCHAR(20)
) AS $$
BEGIN
    -- Log access TRƯỚC KHI return data
    INSERT INTO audit.access_log(
        db_user, application, client_addr,
        schema_name, table_name, operation,
        pii_columns, row_count, classification,
        query_excerpt
    ) VALUES (
        session_user,
        current_setting('application_name', true),
        inet_client_addr(),
        'raw', 'raw_users', 'SELECT',
        ARRAY['email', 'full_name', 'phone'],
        1, 'confidential',
        format('audit.read_user_pii(%s)', p_user_id)
    );

    RETURN QUERY
        SELECT u.user_id, u.email, u.full_name, u.phone, u.country, u.tier
          FROM raw.raw_users u
         WHERE u.user_id = p_user_id;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;


-- ============================================================
-- 4. Bulk read function (cho analytics use cases có justification)
-- ============================================================
CREATE OR REPLACE FUNCTION audit.read_users_pii_bulk(
    p_purpose TEXT,
    p_limit   INTEGER DEFAULT 1000
)
RETURNS TABLE (
    user_id    INTEGER,
    email      VARCHAR(255),
    full_name  VARCHAR(255),
    phone      VARCHAR(20)
) AS $$
DECLARE
    actual_count INTEGER;
BEGIN
    -- Đếm rows sẽ return
    SELECT COUNT(*) INTO actual_count
      FROM raw.raw_users LIMIT p_limit;

    -- Log access
    INSERT INTO audit.access_log(
        db_user, application, client_addr,
        schema_name, table_name, operation,
        pii_columns, row_count, classification,
        query_excerpt, metadata
    ) VALUES (
        session_user,
        current_setting('application_name', true),
        inet_client_addr(),
        'raw', 'raw_users', 'SELECT',
        ARRAY['email', 'full_name', 'phone'],
        actual_count, 'confidential',
        format('audit.read_users_pii_bulk(purpose=%L, limit=%s)', p_purpose, p_limit),
        jsonb_build_object('purpose', p_purpose, 'bulk', true)
    );

    RETURN QUERY
        SELECT u.user_id, u.email, u.full_name, u.phone
          FROM raw.raw_users u
         LIMIT p_limit;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;


-- ============================================================
-- 5. Helper view: query audit log dễ hơn
-- ============================================================
CREATE OR REPLACE VIEW audit.v_recent_pii_access AS
SELECT
    event_time,
    db_user,
    schema_name || '.' || table_name AS table_fq,
    operation,
    array_to_string(pii_columns, ', ') AS columns,
    row_count,
    classification,
    LEFT(query_excerpt, 100) AS query_preview
FROM audit.access_log
WHERE classification IN ('confidential', 'restricted')
  AND event_time > NOW() - INTERVAL '7 days'
ORDER BY event_time DESC;

COMMENT ON VIEW audit.v_recent_pii_access IS
    'Recent PII accesses (7 ngày). Dùng cho compliance dashboard.';


-- ============================================================
-- 6. Daily summary view (cho report)
-- ============================================================
CREATE OR REPLACE VIEW audit.v_daily_pii_summary AS
SELECT
    DATE(event_time)              AS access_date,
    db_user,
    table_name,
    classification,
    COUNT(*)                       AS access_count,
    SUM(row_count)                 AS total_rows,
    array_agg(DISTINCT operation)  AS operations
FROM audit.access_log
WHERE classification IN ('confidential', 'restricted')
GROUP BY DATE(event_time), db_user, table_name, classification
ORDER BY access_date DESC, access_count DESC;
