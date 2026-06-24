-- ============================================================
-- Bảng raw.raw_events — Sink cho Kafka stream
-- ============================================================
-- Mô phỏng "clickstream events" từ app/web đẩy vào Kafka,
-- consumer (Airflow task) đọc và INSERT vào bảng này.
-- ============================================================

\c warehouse;

CREATE TABLE IF NOT EXISTS raw.raw_events (
    event_id        VARCHAR(36) PRIMARY KEY,       -- UUID
    event_type      VARCHAR(50),                   -- page_view, add_to_cart, purchase, ...
    user_id         INTEGER,
    session_id      VARCHAR(36),
    page_url        TEXT,
    product_id      INTEGER,
    properties      JSONB,                         -- key-value tuỳ event
    user_agent      VARCHAR(500),
    ip_address      VARCHAR(45),
    event_time      TIMESTAMP,                     -- thời gian event xảy ra
    ingested_at     TIMESTAMP DEFAULT NOW()        -- khi consumer insert
);

CREATE INDEX IF NOT EXISTS idx_events_user_id   ON raw.raw_events(user_id);
CREATE INDEX IF NOT EXISTS idx_events_type      ON raw.raw_events(event_type);
CREATE INDEX IF NOT EXISTS idx_events_time      ON raw.raw_events(event_time);
CREATE INDEX IF NOT EXISTS idx_events_ingested  ON raw.raw_events(ingested_at);

GRANT ALL ON raw.raw_events TO postgres;
