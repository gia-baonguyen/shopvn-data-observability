# ============================================================
# Makefile — Common commands cho ShopVN project
# ============================================================
# Sử dụng:
#   make help     - Xem tất cả lệnh
#   make up       - Start toàn bộ stack
#   make seed     - Seed dữ liệu lần đầu
#   make pipeline - Chạy pipeline manual
# ============================================================

.PHONY: help up down restart logs ps clean seed pipeline dbt-run dbt-test \
        ge-check chaos chaos-list status urls

help:
	@echo "ShopVN Data Observability Project"
	@echo "=================================="
	@echo ""
	@echo "Setup:"
	@echo "  make up           Start all services"
	@echo "  make down         Stop all services"
	@echo "  make restart      Restart all services"
	@echo "  make clean        Remove all containers + volumes (DESTRUCTIVE)"
	@echo ""
	@echo "Operations:"
	@echo "  make ps           List running containers"
	@echo "  make logs         Tail logs of all services"
	@echo "  make seed         Seed initial data (run once)"
	@echo "  make pipeline     Trigger ETL pipeline manually"
	@echo ""
	@echo "dbt:"
	@echo "  make dbt-deps     Install dbt packages"
	@echo "  make dbt-run      Run all models"
	@echo "  make dbt-test     Run all tests"
	@echo "  make dbt-docs     Serve dbt docs at :8000"
	@echo ""
	@echo "Quality:"
	@echo "  make ge-check     Run Great Expectations checkpoint"
	@echo ""
	@echo "Chaos Testing:"
	@echo "  make chaos-list   List chaos scenarios"
	@echo "  make chaos-drop   Drop 5% rows from orders"
	@echo "  make chaos-null   Inject NULLs to amount"
	@echo "  make chaos-drift  Schema drift (add new column)"
	@echo ""
	@echo "Info:"
	@echo "  make urls         Print all service URLs"
	@echo "  make status       Health check all services"


# ============================================================
# Lifecycle
# ============================================================

up:
	docker compose up -d
	@echo ""
	@echo "✅ Services starting... Wait ~60s for Airflow init."
	@echo "   Run 'make urls' to see all endpoints."

down:
	docker compose down

restart:
	docker compose restart

clean:
	@echo "⚠️  This will delete ALL data (volumes). Type 'yes' to confirm:"
	@read confirm && [ "$$confirm" = "yes" ] && docker compose down -v || echo "Aborted."

ps:
	docker compose ps

logs:
	docker compose logs -f --tail=100

logs-airflow:
	docker compose logs -f airflow-scheduler airflow-webserver

logs-dbt:
	docker compose logs -f dbt


# ============================================================
# Data seeding
# ============================================================

seed:
	@echo "[*] Seeding initial data..."
	docker compose exec airflow-scheduler python /opt/airflow/data_generator/faker_shopvn.py \
		--users 1000 --products 200 --orders-per-day 500 --days 30 --host postgres
	@echo "[✓] Done!"


# ============================================================
# Pipeline operations
# ============================================================

pipeline:
	@echo "[*] Triggering etl_daily_orders DAG..."
	docker compose exec airflow-scheduler airflow dags trigger etl_daily_orders
	@echo "[✓] Triggered. Watch at http://localhost:8080"


# ============================================================
# dbt
# ============================================================

dbt-deps:
	docker compose exec dbt dbt deps

dbt-run:
	docker compose exec dbt dbt run

dbt-run-staging:
	docker compose exec dbt dbt run --select staging

dbt-run-marts:
	docker compose exec dbt dbt run --select marts

dbt-test:
	docker compose exec dbt dbt test

dbt-docs:
	docker compose exec dbt dbt docs generate
	docker compose exec -d dbt dbt docs serve --port 8000 --no-browser
	@echo "📚 dbt docs at http://localhost:8000"

dbt-debug:
	docker compose exec dbt dbt debug


# ============================================================
# Great Expectations (Real GE runner)
# ============================================================

ge-check:
	docker compose exec airflow-scheduler python /opt/airflow/great_expectations/runner.py

ge-orders:
	docker compose exec airflow-scheduler python /opt/airflow/great_expectations/runner.py --suite stg_orders_suite

ge-users:
	docker compose exec airflow-scheduler python /opt/airflow/great_expectations/runner.py --suite stg_users_suite

ge-events:
	docker compose exec airflow-scheduler python /opt/airflow/great_expectations/runner.py --suite raw_events_suite


# ============================================================
# Kafka (V1 — JSON, legacy)
# ============================================================

kafka-produce:
	@echo "Sinh 1000 events JSON vào topic shopvn.events..."
	docker compose exec airflow-scheduler python /opt/airflow/data_generator/kafka_producer.py \
		--bootstrap kafka:9094 --count 1000

kafka-stream:
	@echo "Stream JSON 10 events/s (Ctrl+C to stop)..."
	docker compose exec airflow-scheduler python /opt/airflow/data_generator/kafka_producer.py \
		--bootstrap kafka:9094 --continuous --rate 10

kafka-consume:
	@echo "Consume JSON events từ Kafka → PostgreSQL..."
	docker compose exec airflow-scheduler python /opt/airflow/data_generator/kafka_consumer.py \
		--bootstrap kafka:9094 --host postgres --max-messages 5000 --timeout 15


# ============================================================
# Kafka V2 — Avro + Schema Registry (Level 4 shift-left)
# ============================================================

avro-produce:
	@echo "Sinh 1000 Avro events (schema enforced)..."
	docker compose exec airflow-scheduler python /opt/airflow/data_generator/kafka_producer_avro.py \
		--bootstrap kafka:9094 --schema-registry http://schema-registry:8081 --count 1000

avro-produce-bad:
	@echo "Demo: gửi 20 BAD events (event_type không hợp lệ) — Schema Registry sẽ REJECT..."
	docker compose exec airflow-scheduler python /opt/airflow/data_generator/kafka_producer_avro.py \
		--bootstrap kafka:9094 --schema-registry http://schema-registry:8081 --count 20 --bad-mode

avro-consume:
	@echo "Consume Avro events (deserialize qua Schema Registry) → PostgreSQL..."
	docker compose exec airflow-scheduler python /opt/airflow/data_generator/kafka_consumer_avro.py \
		--bootstrap kafka:9094 --schema-registry http://schema-registry:8081 \
		--host postgres --max-messages 5000 --timeout 15

# ============================================================
# Data Contracts Platform
# ============================================================

contracts-test:
	@echo "Run contract unit tests..."
	python -m pytest tools/contracts/tests/ -v

contracts-validate:
	@echo "Validate tất cả contracts vs JSON schema + MySQL..."
	python -m tools.contracts.validate --all

contracts-validate-fast:
	@echo "Validate tất cả contracts (skip MySQL connection)..."
	python -m tools.contracts.validate --all --skip-mysql --skip-registry

contracts-diff:
	@echo "Compare working contracts vs git HEAD..."
	@for f in contracts/*.contract.yml; do \
		python -m tools.contracts.diff "$$f" || true; \
	done

contracts-generate:
	@echo "Generate Avro + dbt sources + GE suites..."
	python -m tools.contracts.publish --skip-registry

contracts-publish:
	@echo "Generate + publish lên Schema Registry..."
	python -m tools.contracts.publish

contracts-publish-notify:
	@echo "Generate + publish + Telegram notify..."
	python -m tools.contracts.publish --notify-telegram

contracts-ui:
	@echo "Contract Registry UI: http://localhost:8089"
	docker compose up -d contract-registry

contracts-clean:
	rm -rf contracts/_generated/

# ============================================================
# DataOps Bot
# ============================================================

bot-up:
	@echo "Starting DataOps Bot..."
	docker compose up -d --build dataops-bot

bot-logs:
	docker logs -f shopvn-dataops-bot

bot-health:
	@curl -s http://localhost:8090/health | python -m json.tool

bot-restart:
	docker compose restart dataops-bot

bot-down:
	docker compose stop dataops-bot && docker compose rm -f dataops-bot

# ============================================================
# Data Governance (PII Detection + Audit Logging)
# ============================================================

governance-scan:
	@echo "Scan MySQL + Postgres → governance/pii_inventory.json..."
	python -m tools.governance.detect_pii --scan all

governance-scan-mysql:
	python -m tools.governance.detect_pii --scan mysql

governance-scan-postgres:
	python -m tools.governance.detect_pii --scan postgres

governance-audit-apply:
	@echo "Apply audit schema + triggers vào running postgres..."
	docker cp postgres/init/05-audit-schema.sql shopvn-postgres:/tmp/
	docker cp postgres/init/06-audit-triggers.sql shopvn-postgres:/tmp/
	docker exec shopvn-postgres psql -U postgres -f /tmp/05-audit-schema.sql
	docker exec shopvn-postgres psql -U postgres -f /tmp/06-audit-triggers.sql

governance-audit-log:
	@echo "Recent PII accesses (7 ngày qua):"
	@docker exec shopvn-postgres psql -U postgres -d warehouse -c \
		"SELECT event_time, db_user, table_fq, operation, columns, row_count FROM audit.v_recent_pii_access LIMIT 20;"

governance-audit-summary:
	@echo "Daily PII access summary:"
	@docker exec shopvn-postgres psql -U postgres -d warehouse -c \
		"SELECT * FROM audit.v_daily_pii_summary LIMIT 20;"

governance-pii-registry:
	@echo "PII columns đã đăng ký:"
	@docker exec shopvn-postgres psql -U postgres -d warehouse -c \
		"SELECT schema_name, table_name, column_name, classification, masking_policy, source FROM audit.pii_columns_registry;"

# ---- Layer C: Masking Views ----

governance-views-generate:
	@echo "Generate masked views từ contracts/*.yml..."
	python -m tools.governance.generate_masked_views

governance-views-apply:
	@echo "Apply roles + generated views vào postgres..."
	docker cp postgres/init/07-governance-roles.sql shopvn-postgres:/tmp/
	docker exec shopvn-postgres psql -U postgres -f /tmp/07-governance-roles.sql
	docker cp governance/_generated/masked_views.sql shopvn-postgres:/tmp/
	docker exec shopvn-postgres psql -U postgres -f /tmp/masked_views.sql

governance-demo-roles:
	@echo "=== As postgres (real PII) ==="
	@docker exec shopvn-postgres psql -U postgres -d warehouse -c \
		"SELECT user_id, email, full_name, phone FROM staging.users_masked LIMIT 3;"
	@echo "=== As analyst (partial mask) ==="
	@docker exec -e PGPASSWORD=analyst_demo shopvn-postgres psql -U analyst -d warehouse -c \
		"SELECT user_id, email, full_name, phone FROM staging.users_masked LIMIT 3;"
	@echo "=== As ml_engineer (md5 hash) ==="
	@docker exec -e PGPASSWORD=ml_engineer_demo shopvn-postgres psql -U ml_engineer -d warehouse -c \
		"SELECT user_id, email, full_name FROM staging.users_masked LIMIT 3;"

# ---- Layer D: GDPR Service ----

gdpr-up:
	docker compose up -d --build gdpr-service

gdpr-logs:
	docker logs -f shopvn-gdpr-service

gdpr-health:
	@curl -s http://localhost:8094/health | python -m json.tool

gdpr-audit:
	@echo "Recent GDPR forget tickets:"
	@curl -s "http://localhost:8094/gdpr/audit?limit=10" | python -m json.tool

gdpr-restart:
	docker compose restart gdpr-service

# ---- Layer E: Policy Engine ----

policy-check:
	@echo "Run tất cả policies → audit.policy_violations"
	python -m tools.governance.check_policies --all

policy-check-dry:
	python -m tools.governance.check_policies --all --dry-run

policy-list:
	@echo "Policies available:"
	@ls -1 governance/policies/*.yml | sed 's|.*/||; s|.yml||'

policy-violations:
	@echo "Active violations:"
	@docker exec shopvn-postgres psql -U postgres -d warehouse -c \
		"SELECT violation_id, detected_at, policy_name, severity, target FROM audit.policy_violations WHERE NOT resolved ORDER BY detected_at DESC;"

# ---- Layer F: Compliance Dashboard ----

compliance-up:
	docker compose up -d --build compliance-ui
	@echo "Dashboard: http://localhost:8093"

compliance-logs:
	docker logs -f shopvn-compliance-ui

compliance-score:
	@curl -s http://localhost:8093/api/score | python -m json.tool

compliance-open:
	@echo "Open browser: http://localhost:8093"

# ============================================================
# OpenTelemetry Distributed Tracing
# ============================================================

jaeger-up:
	docker compose up -d jaeger
	@echo "Jaeger UI: http://localhost:16686"

jaeger-logs:
	docker logs -f shopvn-jaeger

otel-services:
	@echo "Services exporting traces (last 5min):"
	@curl -s http://localhost:16686/api/services | python -m json.tool

otel-demo:
	@echo "Trigger GDPR forget → generate distributed trace..."
	@curl -s -X POST http://localhost:8094/gdpr/forget-request \
		-H "Content-Type: application/json" \
		-d '{"user_id": 500, "requested_by": "otel-demo@shopvn.local", "reason": "OTel demo"}' | python -m json.tool
	@echo
	@echo "Wait 5s for trace export..."
	@sleep 5
	@echo "View trace tại: http://localhost:16686/search?service=shopvn-gdpr-service&lookback=1m"

otel-restart-all:
	docker compose restart gdpr-service telegram-bridge dataops-bot compliance-ui contract-registry

# ============================================================
# Chaos Engineering
# ============================================================

chaos-up:
	docker compose up -d --build chaos-service
	@echo "Chaos service: http://localhost:8095"

chaos-list:
	@curl -s http://localhost:8095/chaos/list | python -m json.tool

chaos-trigger:
	@echo "Trigger random chaos experiment (60s duration)..."
	@curl -s -X POST http://localhost:8095/chaos/start \
		-H "Content-Type: application/json" \
		-d '{"experiment":"kafka_pause_consumer","duration_seconds":60,"triggered_by":"manual:make"}' \
		| python -m json.tool

chaos-history:
	@curl -s "http://localhost:8095/chaos/history?limit=10" | python -m json.tool

chaos-control-on:
	@curl -s -X POST "http://localhost:8095/chaos/control?enabled=true&updated_by=make" | python -m json.tool

chaos-control-off:
	@curl -s -X POST "http://localhost:8095/chaos/control?enabled=false&updated_by=make" | python -m json.tool

# ============================================================
# Data Lineage (OpenLineage + Marquez)
# ============================================================

lineage-namespaces:
	@curl -s http://localhost:5000/api/v1/namespaces | python -m json.tool

lineage-graph:
	@echo "Lineage cho dataset (set TABLE=...):"
	@curl -s "http://localhost:5000/api/v1/lineage?nodeId=dataset:postgres:warehouse.raw.$(or $(TABLE),raw_users)&depth=3" | python -m json.tool | head -50

lineage-cdc-jobs:
	@curl -s http://localhost:5000/api/v1/namespaces/cdc/jobs | python -m json.tool

lineage-gdpr-jobs:
	@curl -s http://localhost:5000/api/v1/namespaces/gdpr/jobs | python -m json.tool

lineage-ui:
	@echo "Marquez UI: http://localhost:3000"
	@echo "Compliance UI lineage tab: http://localhost:8093/lineage"

schema-list:
	@echo "Subjects trong Schema Registry:"
	@curl -s http://localhost:8081/subjects | python -m json.tool

schema-show:
	@echo "Schema mới nhất cho shopvn.events-value:"
	@curl -s http://localhost:8081/subjects/shopvn.events-value/versions/latest | python -m json.tool


# ============================================================
# MySQL + Debezium CDC (Option C)
# ============================================================

mysql-seed:
	@echo "Insert 1000 users + 200 products + 5000 orders vào MySQL OLTP..."
	docker compose exec airflow-scheduler python /opt/airflow/data_generator/faker_mysql.py \
		--host mysql --users 1000 --products 200 --orders 5000

mysql-orders:
	@echo "Insert 500 orders mới..."
	docker compose exec airflow-scheduler python /opt/airflow/data_generator/faker_mysql.py \
		--host mysql --orders 500

mysql-bad-orders:
	@echo "Demo validation: insert 500 orders với 5% invalid..."
	docker compose exec airflow-scheduler python /opt/airflow/data_generator/faker_mysql.py \
		--host mysql --orders 500 --inject-bad

mysql-shell:
	docker compose exec mysql mysql -uapp -papp shopvn_app

mysql-dlq:
	@echo "Dead Letter Queue (rejected INSERTs):"
	docker compose exec mysql mysql -uapp -papp shopvn_app -e \
		"SELECT table_name, error_reason, rejected_at FROM oltp_dlq ORDER BY rejected_at DESC LIMIT 20;"

mysql-counts:
	docker compose exec mysql mysql -uapp -papp shopvn_app -e \
		"SELECT 'users' AS tbl, COUNT(*) AS rows FROM users \
		UNION ALL SELECT 'products', COUNT(*) FROM products \
		UNION ALL SELECT 'orders', COUNT(*) FROM orders \
		UNION ALL SELECT 'oltp_dlq', COUNT(*) FROM oltp_dlq;"


# === Debezium ===
debezium-status:
	@echo "Connector status:"
	@curl -s http://localhost:8083/connectors/shopvn-mysql-connector/status | python -m json.tool

debezium-list:
	@curl -s http://localhost:8083/connectors

debezium-tasks:
	@curl -s http://localhost:8083/connectors/shopvn-mysql-connector/tasks | python -m json.tool

debezium-restart:
	@curl -s -X POST http://localhost:8083/connectors/shopvn-mysql-connector/restart


# === CDC consumer ===
cdc-consume:
	@echo "Consume CDC events từ MySQL → PostgreSQL warehouse..."
	docker compose exec airflow-scheduler python /opt/airflow/data_generator/cdc_consumer_mysql.py \
		--bootstrap kafka:9094 --pg-host postgres --timeout 15

cdc-topics:
	@echo "CDC topics trong Kafka:"
	@docker compose exec kafka kafka-topics --bootstrap-server kafka:9094 --list | grep shopvn.shopvn_app

cdc-events-sample:
	@echo "Sample 3 events từ orders topic:"
	docker compose exec kafka kafka-console-consumer \
		--bootstrap-server kafka:9094 \
		--topic shopvn.shopvn_app.orders \
		--from-beginning --max-messages 3

kafka-topics:
	docker compose exec kafka kafka-topics.sh --bootstrap-server kafka:9094 --list

kafka-describe:
	docker compose exec kafka kafka-topics.sh --bootstrap-server kafka:9094 \
		--describe --topic shopvn.events

kafka-events-count:
	docker compose exec postgres psql -U postgres -d warehouse -c \
		"SELECT COUNT(*) AS total_events FROM raw.raw_events;"


# ============================================================
# Telegram
# ============================================================

telegram-health:
	curl -s http://localhost:8088/health | python -m json.tool

telegram-test:
	@echo "Gửi test message tới Telegram..."
	curl -s -X POST http://localhost:8088/custom \
		-H "Content-Type: application/json" \
		-d '{"text": "🧪 <b>Test message</b> từ ShopVN platform"}' | python -m json.tool

telegram-logs:
	docker compose logs -f telegram-bridge


# ============================================================
# Chaos testing
# ============================================================

chaos-list:
	@echo "Available scenarios:"
	@echo "  - drop_rows       (xóa rows)"
	@echo "  - inject_nulls    (NULL injection)"
	@echo "  - duplicate_rows  (duplicate orders)"
	@echo "  - schema_drift    (add column)"
	@echo "  - semantic_drift  (new enum value)"
	@echo "  - freshness_break (stale data)"

chaos-drop:
	python scripts/chaos_monkey.py --scenario drop_rows --severity 0.05 --confirm

chaos-null:
	python scripts/chaos_monkey.py --scenario inject_nulls --column amount --severity 0.10 --confirm

chaos-drift:
	python scripts/chaos_monkey.py --scenario schema_drift --confirm

chaos-semantic:
	python scripts/chaos_monkey.py --scenario semantic_drift --confirm


# ============================================================
# Info
# ============================================================

urls:
	@echo ""
	@echo "🌐 Service URLs:"
	@echo "  Airflow         http://localhost:8082   (admin/admin)"
	@echo "  Marquez (UI)    http://localhost:3000"
	@echo "  Marquez API     http://localhost:5000"
	@echo "  Prometheus      http://localhost:9090"
	@echo "  Grafana         http://localhost:3030   (admin/admin)"
	@echo "  Alertmanager    http://localhost:9093"
	@echo "  PostgreSQL      localhost:5432          (postgres/postgres)"
	@echo ""

status:
	@docker compose ps --format "table {{.Name}}\t{{.Status}}\t{{.Ports}}"
