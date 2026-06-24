-- ============================================================
-- Tạo Debezium user với quyền replication
-- ============================================================
-- Debezium connector cần:
--   - SELECT để snapshot ban đầu
--   - RELOAD, SHOW DATABASES, REPLICATION SLAVE, REPLICATION CLIENT
--     để đọc binlog
-- ============================================================

CREATE USER IF NOT EXISTS 'debezium'@'%' IDENTIFIED BY 'debeziumpass';

GRANT SELECT, RELOAD, SHOW DATABASES, REPLICATION SLAVE, REPLICATION CLIENT
    ON *.* TO 'debezium'@'%';

-- Schema history topic write
GRANT ALL PRIVILEGES ON shopvn_app.* TO 'debezium'@'%';

FLUSH PRIVILEGES;

-- Verify
SELECT user, host FROM mysql.user WHERE user IN ('app', 'debezium');
SHOW MASTER STATUS;
