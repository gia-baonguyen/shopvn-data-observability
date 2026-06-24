-- ============================================================
-- Governance Roles — 3-tier PII access model
-- ============================================================
-- Idempotent. Tự động chạy fresh init. Deployments hiện hữu:
--   docker cp postgres/init/07-governance-roles.sql shopvn-postgres:/tmp/
--   docker exec shopvn-postgres psql -U postgres -f /tmp/07-governance-roles.sql
--
-- Role hierarchy (theo BVDLCN 2023):
--   pii_officer  — Data Protection Officer, xem real PII (audit khi access)
--   analyst      — Business analyst, xem masked PII (e.g. "ng***@gmail.com")
--   ml_engineer  — ML team, xem hashed PII (cho feature engineering)
-- ============================================================

\c warehouse;

-- ============================================================
-- 1. Create roles nếu chưa có (DO block để conditional)
-- ============================================================
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'pii_officer') THEN
        CREATE ROLE pii_officer LOGIN PASSWORD 'pii_officer_demo'
            CONNECTION LIMIT 5;
        COMMENT ON ROLE pii_officer IS 'DPO role — full PII access, audit-logged.';
    END IF;

    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'analyst') THEN
        CREATE ROLE analyst LOGIN PASSWORD 'analyst_demo'
            CONNECTION LIMIT 10;
        COMMENT ON ROLE analyst IS 'Business analyst — masked PII only.';
    END IF;

    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'ml_engineer') THEN
        CREATE ROLE ml_engineer LOGIN PASSWORD 'ml_engineer_demo'
            CONNECTION LIMIT 5;
        COMMENT ON ROLE ml_engineer IS 'ML engineer — hashed PII (consistent across rows).';
    END IF;
END $$;


-- ============================================================
-- 2. Grant base permissions
-- ============================================================
-- Mọi role được CONNECT + USAGE trên các schemas
GRANT CONNECT ON DATABASE warehouse TO pii_officer, analyst, ml_engineer;
GRANT USAGE ON SCHEMA raw       TO pii_officer, analyst, ml_engineer;
GRANT USAGE ON SCHEMA staging   TO pii_officer, analyst, ml_engineer;
GRANT USAGE ON SCHEMA marts     TO pii_officer, analyst, ml_engineer;
GRANT USAGE ON SCHEMA audit     TO pii_officer;  -- chỉ DPO xem audit log

-- Audit log: pii_officer xem được mọi access (transparency)
GRANT SELECT ON ALL TABLES IN SCHEMA audit TO pii_officer;

-- raw_users: KHÔNG grant SELECT direct cho analyst/ml_engineer
-- → buộc phải qua masked views (sẽ tạo ở generate_masked_views.py)
-- pii_officer được SELECT direct vì có audit trigger track họ
GRANT SELECT ON raw.raw_users TO pii_officer;

-- Tables không PII: free access
GRANT SELECT ON raw.raw_orders, raw.raw_products TO pii_officer, analyst, ml_engineer;


-- ============================================================
-- 3. Helper: query "current role classification level"
-- ============================================================
CREATE OR REPLACE FUNCTION audit.current_role_level() RETURNS TEXT AS $$
BEGIN
    -- Trả về max classification level role hiện tại được phép xem
    IF session_user IN ('postgres', 'pii_officer') THEN
        RETURN 'restricted';
    ELSIF session_user = 'analyst' THEN
        RETURN 'internal';  -- analyst chỉ xem confidential qua MASKING
    ELSIF session_user = 'ml_engineer' THEN
        RETURN 'internal';  -- ml_engineer xem qua HASH
    ELSE
        RETURN 'public';
    END IF;
END;
$$ LANGUAGE plpgsql STABLE;
