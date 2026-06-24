-- ============================================================
-- Audit Schema — Track mọi PII access
-- ============================================================
-- Idempotent. Tự động chạy lần đầu init volume.
-- Cho deployments hiện hữu chạy thủ công 1 lần:
--   docker cp postgres/init/05-audit-schema.sql shopvn-postgres:/tmp/
--   docker exec shopvn-postgres psql -U postgres -f /tmp/05-audit-schema.sql
-- ============================================================

\c warehouse;

CREATE SCHEMA IF NOT EXISTS audit;

-- ============================================================
-- audit.access_log — main audit table
-- ============================================================
CREATE TABLE IF NOT EXISTS audit.access_log (
    log_id         BIGSERIAL PRIMARY KEY,
    event_time     TIMESTAMP NOT NULL DEFAULT NOW(),
    db_user        TEXT NOT NULL,                -- session_user
    application    TEXT,                          -- application_name từ connection
    client_addr    INET,                          -- IP client
    schema_name    TEXT NOT NULL,
    table_name     TEXT NOT NULL,
    operation      TEXT NOT NULL                  -- SELECT/INSERT/UPDATE/DELETE/TRUNCATE
                    CHECK (operation IN ('SELECT', 'INSERT', 'UPDATE', 'DELETE', 'TRUNCATE')),
    pii_columns    TEXT[],                        -- columns đụng tới (sẽ populate sau)
    row_count      BIGINT,                        -- bao nhiêu rows ảnh hưởng (best-effort)
    classification TEXT                           -- max classification: confidential/restricted
                    CHECK (classification IN ('public', 'internal', 'confidential', 'restricted')),
    query_excerpt  TEXT,                          -- 500 chars đầu của query (truncated)
    metadata       JSONB DEFAULT '{}'::jsonb      -- extra fields nếu cần
);

CREATE INDEX IF NOT EXISTS idx_audit_event_time      ON audit.access_log(event_time DESC);
CREATE INDEX IF NOT EXISTS idx_audit_user_time       ON audit.access_log(db_user, event_time DESC);
CREATE INDEX IF NOT EXISTS idx_audit_table           ON audit.access_log(schema_name, table_name);
CREATE INDEX IF NOT EXISTS idx_audit_classification  ON audit.access_log(classification)
    WHERE classification IN ('confidential', 'restricted');

COMMENT ON TABLE audit.access_log IS
    'Append-only audit log của mọi PII access. Retention: 365d (cho GDPR Art. 30).';


-- ============================================================
-- audit.pii_columns_registry — Catalog PII columns được track
-- ============================================================
-- Populate từ contracts/*.yml (manual hoặc auto từ Layer A scanner).
-- Triggers sẽ join với table này để biết column nào cần log.
CREATE TABLE IF NOT EXISTS audit.pii_columns_registry (
    registry_id     SERIAL PRIMARY KEY,
    schema_name     TEXT NOT NULL,
    table_name      TEXT NOT NULL,
    column_name     TEXT NOT NULL,
    classification  TEXT NOT NULL
                     CHECK (classification IN ('public', 'internal', 'confidential', 'restricted')),
    masking_policy  TEXT
                     CHECK (masking_policy IS NULL OR masking_policy IN ('none', 'partial', 'hash', 'full')),
    registered_at   TIMESTAMP NOT NULL DEFAULT NOW(),
    source          TEXT,                         -- "contract:users.contract.yml" hoặc "scanner:pii_inventory.json"
    UNIQUE (schema_name, table_name, column_name)
);

CREATE INDEX IF NOT EXISTS idx_pii_registry_table
    ON audit.pii_columns_registry(schema_name, table_name);

COMMENT ON TABLE audit.pii_columns_registry IS
    'Catalog các PII column. Update qua tools/governance/sync_registry.py.';


-- ============================================================
-- Seed initial registry từ users contract (manual snapshot)
-- ============================================================
INSERT INTO audit.pii_columns_registry
    (schema_name, table_name, column_name, classification, masking_policy, source)
VALUES
    ('raw', 'raw_users', 'email',     'confidential', 'partial', 'contract:users.contract.yml'),
    ('raw', 'raw_users', 'full_name', 'confidential', 'partial', 'contract:users.contract.yml'),
    ('raw', 'raw_users', 'phone',     'confidential', 'partial', 'contract:users.contract.yml')
ON CONFLICT (schema_name, table_name, column_name) DO UPDATE
SET classification = EXCLUDED.classification,
    masking_policy = EXCLUDED.masking_policy,
    source         = EXCLUDED.source,
    registered_at  = NOW();


-- ============================================================
-- audit.gdpr_log — Forget request log (Sprint 2 sẽ extend)
-- ============================================================
CREATE TABLE IF NOT EXISTS audit.gdpr_log (
    ticket_id      TEXT PRIMARY KEY,
    user_id        INTEGER NOT NULL,
    requested_by   TEXT NOT NULL,
    reason         TEXT,
    requested_at   TIMESTAMP NOT NULL DEFAULT NOW(),
    status         TEXT NOT NULL DEFAULT 'pending'
                    CHECK (status IN ('pending', 'in_progress', 'completed', 'failed')),
    completed_at   TIMESTAMP,
    affected_rows  JSONB,                         -- {"raw.raw_users": 1, "raw.raw_orders": 47}
    error_message  TEXT
);

CREATE INDEX IF NOT EXISTS idx_gdpr_user ON audit.gdpr_log(user_id);
CREATE INDEX IF NOT EXISTS idx_gdpr_status ON audit.gdpr_log(status) WHERE status != 'completed';


-- ============================================================
-- audit.policy_violations — Sprint 3 placeholder
-- ============================================================
CREATE TABLE IF NOT EXISTS audit.policy_violations (
    violation_id   BIGSERIAL PRIMARY KEY,
    detected_at    TIMESTAMP NOT NULL DEFAULT NOW(),
    policy_name    TEXT NOT NULL,
    severity       TEXT NOT NULL CHECK (severity IN ('error', 'warn', 'info')),
    target         TEXT NOT NULL,                 -- file:dbt/models/marts/fct.sql or schema.table
    description    TEXT,
    resolved       BOOLEAN DEFAULT FALSE,
    resolved_at    TIMESTAMP,
    resolved_by    TEXT
);

CREATE INDEX IF NOT EXISTS idx_violations_unresolved
    ON audit.policy_violations(detected_at DESC) WHERE NOT resolved;


-- ============================================================
-- Grants
-- ============================================================
-- Mọi service account write vào audit.access_log nhưng KHÔNG được modify
-- (append-only). pii_officer role có quyền read full.
GRANT USAGE ON SCHEMA audit TO postgres;
GRANT INSERT ON audit.access_log TO postgres;
GRANT SELECT ON ALL TABLES IN SCHEMA audit TO postgres;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA audit TO postgres;

-- Vietnamese audit comment cho documentation
COMMENT ON SCHEMA audit IS
    'Schema lưu audit trail — bắt buộc theo BVDLCN 2023 Art. 30 (records of processing).';
