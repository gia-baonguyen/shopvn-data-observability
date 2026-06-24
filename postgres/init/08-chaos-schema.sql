-- ============================================================
-- Chaos Engineering — Experiment audit trail
-- ============================================================
-- Track mọi fault injection experiment: target, duration, observations.
-- Idempotent. Apply via make chaos-up hoặc:
--   docker cp postgres/init/08-chaos-schema.sql shopvn-postgres:/tmp/
--   docker exec shopvn-postgres psql -U postgres -f /tmp/08-chaos-schema.sql
-- ============================================================

\c warehouse;

CREATE TABLE IF NOT EXISTS audit.chaos_experiments (
    chaos_id       BIGSERIAL PRIMARY KEY,
    started_at     TIMESTAMP NOT NULL DEFAULT NOW(),
    ended_at       TIMESTAMP,
    experiment     TEXT NOT NULL,
                    -- postgres_slow | kafka_pause_consumer | mysql_kill_connections
                    -- network_lag   | cdc_consumer_crash   | faker_pause
    target         TEXT NOT NULL,
    duration_s     INTEGER NOT NULL,
    triggered_by   TEXT NOT NULL,   -- manual:user@, scheduled, ci
    status         TEXT NOT NULL DEFAULT 'running'
                    CHECK (status IN ('running','completed','failed','aborted')),
    observations   JSONB DEFAULT '{}'::jsonb,
                    -- {error_spans:5, dag_failures:1, recovery_s:42}
    recovery_s     INTEGER,
    notes          TEXT
);

CREATE INDEX IF NOT EXISTS idx_chaos_started_at  ON audit.chaos_experiments(started_at DESC);
CREATE INDEX IF NOT EXISTS idx_chaos_status      ON audit.chaos_experiments(status) WHERE status = 'running';
CREATE INDEX IF NOT EXISTS idx_chaos_experiment  ON audit.chaos_experiments(experiment);

COMMENT ON TABLE audit.chaos_experiments IS
    'Chaos engineering experiment log. Append-only (UPDATE chỉ trên status + observations).';


-- ============================================================
-- Flag để pause chaos manually (safety override)
-- ============================================================
CREATE TABLE IF NOT EXISTS audit.chaos_control (
    control_key    TEXT PRIMARY KEY,
    enabled        BOOLEAN NOT NULL,
    updated_at     TIMESTAMP DEFAULT NOW(),
    updated_by     TEXT
);

INSERT INTO audit.chaos_control (control_key, enabled, updated_by)
VALUES ('hourly_dag_enabled', TRUE, 'init')
ON CONFLICT (control_key) DO NOTHING;


-- ============================================================
-- View: recent experiments summary
-- ============================================================
CREATE OR REPLACE VIEW audit.v_chaos_recent AS
SELECT
    chaos_id,
    started_at,
    experiment,
    target,
    duration_s,
    status,
    recovery_s,
    observations->>'error_spans' AS error_spans,
    observations->>'dag_failures' AS dag_failures,
    triggered_by
FROM audit.chaos_experiments
WHERE started_at > NOW() - INTERVAL '7 days'
ORDER BY started_at DESC;
