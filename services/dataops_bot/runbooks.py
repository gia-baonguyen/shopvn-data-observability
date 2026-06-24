"""
============================================================
Runbook Templates — Zero LLM, deterministic incident playbooks
============================================================
Mapping incident_type → {diagnose, fix, reference}.

Format mỗi runbook:
    {
        "title":       Tên ngắn gọn,
        "symptoms":    Dấu hiệu user thấy (giúp pattern match),
        "diagnose":    Commands READ-ONLY để chẩn đoán,
        "fix":         Commands có thể MUTATE — nên human approve,
        "reference":   Pointer tới code / docs liên quan,
    }
============================================================
"""

import html
from typing import Dict, List, Optional


RUNBOOKS: Dict[str, Dict] = {
    "schema_drift": {
        "title": "Schema Drift (MySQL ≠ Contract)",
        "symptoms": [
            "validate_contracts task fails",
            "Cột mới xuất hiện ở MySQL chưa khai báo trong contract YAML",
            "Cột bị xóa ở MySQL nhưng contract vẫn require",
        ],
        "diagnose": [
            "# 1. Run contract validator để xác định cột nào drift",
            "python -m tools.contracts.validate --all",
            "",
            "# 2. So sánh MySQL columns vs contract",
            "docker exec shopvn-mysql mysql -uapp -papp shopvn_app -e 'DESC orders'",
            "",
            "# 3. Xem version contract hiện tại",
            "grep -E '^  version:' contracts/*.contract.yml",
        ],
        "fix": [
            "# Option A — ADDITIVE: backend thật sự cần cột mới",
            "#   1. Edit contracts/<entity>.contract.yml: thêm field vào schema.fields",
            "#   2. Bump metadata.version (1.0.0 → 1.1.0)",
            "#   3. python -m tools.contracts.publish --skip-registry",
            "#   4. Commit + PR cho data-team review",
            "",
            "# Option B — ROLLBACK: drift là accident, gỡ cột ở MySQL",
            "docker exec shopvn-mysql mysql -uapp -papp shopvn_app \\",
            "    -e 'ALTER TABLE <table> DROP COLUMN <column>'",
        ],
        "reference": "contracts/README.md, tools/contracts/diff.py:classify_severity()",
    },

    "sla_freshness_breach": {
        "title": "SLA Freshness Breach (data quá cũ)",
        "symptoms": [
            "contracts_sla_check DAG fails với 'X SLA violations'",
            "Telegram alert: 'freshness target=Xm actual=Ym'",
            "Warehouse raw_<table>.ingested_at quá xa now()",
        ],
        "diagnose": [
            "# 1. Check CDC lag (Debezium ↔ Kafka)",
            "curl -s http://localhost:9308/metrics | grep cdc_lag_seconds",
            "",
            "# 2. Check Kafka consumer group lag",
            "docker exec shopvn-kafka kafka-consumer-groups.sh \\",
            "    --bootstrap-server kafka:9094 --describe \\",
            "    --group shopvn-cdc-warehouse",
            "",
            "# 3. Check Debezium connector status",
            "curl -s http://localhost:8083/connectors/shopvn-mysql-connector/status | jq",
            "",
            "# 4. Check last ingested timestamp",
            "docker exec shopvn-postgres psql -U postgres -d warehouse -c \\",
            "    \"SELECT max(ingested_at) FROM raw.raw_orders\"",
        ],
        "fix": [
            "# 1. Restart Debezium nếu connector RUNNING nhưng lag",
            "docker compose restart debezium",
            "",
            "# 2. Re-trigger ETL DAG để force ingest",
            "curl -X POST -u admin:admin -H 'Content-Type: application/json' \\",
            "    -d '{}' http://localhost:8082/api/v1/dags/etl_daily_orders/dagRuns",
            "",
            "# 3. Nếu Faker producer dừng → restart",
            "docker compose restart data-generator",
        ],
        "reference": "airflow/dags/contracts_sla_check.py:check_all_contracts_sla()",
    },

    "ge_test_fail": {
        "title": "Great Expectations Suite Failure",
        "symptoms": [
            "ge_validate task fails trong etl_daily_orders",
            "metadata.quality_check_results có status='fail'",
            "GE report HTML hiện expectations màu đỏ",
        ],
        "diagnose": [
            "# 1. Xem kết quả check gần nhất",
            "docker exec shopvn-postgres psql -U postgres -d warehouse -c \\",
            "    \"SELECT table_name, check_name, status, expected, actual",
            "     FROM metadata.quality_check_results",
            "     WHERE checked_at > NOW() - INTERVAL '1 hour'",
            "     AND status='fail' ORDER BY checked_at DESC\"",
            "",
            "# 2. Re-run GE manually để debug",
            "docker exec shopvn-airflow-scheduler python /opt/airflow/great_expectations/runner.py",
        ],
        "fix": [
            "# Diagnose CAUSE trước:",
            "#   - Bad data từ Faker? → fix data_generator/faker_mysql.py validation",
            "#   - Expectation quá strict? → adjust threshold trong suite JSON",
            "#   - Contract drift? → run runbook 'schema_drift'",
            "",
            "# Nếu là bad data ở 1 batch cụ thể (rare):",
            "# DELETE FROM raw.raw_<table> WHERE <bad_condition>;",
            "# Sau đó re-trigger DAG",
        ],
        "reference": "great_expectations/expectations/, great_expectations/runner.py",
    },

    "cdc_lag_spike": {
        "title": "CDC Lag Spike (Debezium chậm)",
        "symptoms": [
            "Prometheus alert CDCLagHigh firing",
            "cdc_lag_seconds > 60s liên tục",
            "Kafka topic lag tăng đều",
        ],
        "diagnose": [
            "# 1. Check Debezium connector status",
            "curl -s http://localhost:8083/connectors/shopvn-mysql-connector/status | jq",
            "",
            "# 2. Check MySQL binlog position",
            "docker exec shopvn-mysql mysql -uroot -prootpass -e 'SHOW MASTER STATUS\\G'",
            "",
            "# 3. Check Kafka topic offset",
            "docker exec shopvn-kafka kafka-run-class.sh kafka.tools.GetOffsetShell \\",
            "    --broker-list kafka:9094 --topic shopvn.shopvn_app.orders",
            "",
            "# 4. Check consumer group",
            "docker exec shopvn-kafka kafka-consumer-groups.sh \\",
            "    --bootstrap-server kafka:9094 --describe \\",
            "    --group shopvn-cdc-warehouse",
        ],
        "fix": [
            "# 1. Restart connector (giữ offset)",
            "curl -X POST http://localhost:8083/connectors/shopvn-mysql-connector/restart",
            "",
            "# 2. Nếu connector DEAD → recreate",
            "docker compose restart debezium",
            "",
            "# 3. Scale Kafka consumer (nếu nhiều partitions): tăng max.poll.records",
            "# Edit data_generator/cdc_consumer_mysql.py — KafkaConsumer config",
        ],
        "reference": "kafka/debezium/register-mysql-connector.json, monitoring/cdc_lag_exporter/",
    },

    "dbt_test_fail": {
        "title": "dbt Test Failure (not_null / unique / accepted_values)",
        "symptoms": [
            "dbt_test_staging hoặc dbt_test_marts task fails",
            "Log dbt: 'ERROR' counter > 0",
            "Database Error in test source_not_null_*",
        ],
        "diagnose": [
            "# 1. Xem dbt log để biết test nào fail",
            "# Trong Airflow UI → DAG etl_daily_orders → task dbt_test_staging → log",
            "",
            "# 2. Re-run dbt test manually",
            "docker exec shopvn-dbt bash -c 'cd /usr/app && dbt test --select staging --store-failures'",
            "",
            "# 3. Check failing rows (dbt store_failures table)",
            "docker exec shopvn-postgres psql -U postgres -d warehouse -c \\",
            "    \"SELECT table_name FROM information_schema.tables",
            "     WHERE table_schema='dbt_test__audit'\"",
        ],
        "fix": [
            "# Option A: data thật sự thiếu/sai → fix source",
            "#   - Update CDC consumer để map field đúng",
            "#   - Backfill rows cũ qua SQL UPDATE",
            "",
            "# Option B: contract khai báo sai (vd: nullable: false nhưng business cho phép null)",
            "#   - Edit contract YAML",
            "#   - python -m tools.contracts.publish --skip-registry",
            "",
            "# Option C: dbt test quá strict",
            "#   - Edit dbt/models/staging/<model>.yml hoặc sources.yml",
            "#   - Lưu ý: sources.yml AUTO-GENERATED, sửa contract thay vì sửa file",
        ],
        "reference": "dbt/models/staging/, contracts/*.contract.yml",
    },

    "dag_failure": {
        "title": "Airflow DAG Failure (generic)",
        "symptoms": [
            "DAG state = failed trong UI",
            "Task có state failed hoặc upstream_failed",
            "Email/Telegram alert từ Airflow callback",
        ],
        "diagnose": [
            "# 1. List failed task instances",
            "curl -u admin:admin \\",
            "    'http://localhost:8082/api/v1/dags/<DAG_ID>/dagRuns/<RUN_ID>/taskInstances?state=failed' | jq",
            "",
            "# 2. Get log của failed task",
            "curl -u admin:admin \\",
            "    'http://localhost:8082/api/v1/dags/<DAG_ID>/dagRuns/<RUN_ID>/taskInstances/<TASK_ID>/logs/1'",
            "",
            "# 3. Check Airflow scheduler logs",
            "docker logs shopvn-airflow-scheduler --tail 100",
        ],
        "fix": [
            "# 1. Sau khi fix root cause → clear failed run",
            "curl -X POST -u admin:admin \\",
            "    'http://localhost:8082/api/v1/dags/<DAG_ID>/clearTaskInstances' \\",
            "    -H 'Content-Type: application/json' \\",
            "    -d '{\"dry_run\": false, \"only_failed\": true}'",
            "",
            "# 2. Hoặc trigger lại từ đầu",
            "curl -X POST -u admin:admin -H 'Content-Type: application/json' \\",
            "    -d '{}' http://localhost:8082/api/v1/dags/<DAG_ID>/dagRuns",
        ],
        "reference": "airflow/dags/, Airflow UI http://localhost:8082",
    },
}


# ============================================================
# Pattern matching: text → runbook key
# ============================================================
# Heuristic keyword → runbook. User gửi text alert, ta cố guess.
KEYWORDS_TO_RUNBOOK: List[tuple] = [
    # (keywords, runbook_key)
    (["schema", "drift", "validate_contracts", "không có trong contract"], "schema_drift"),
    (["sla", "freshness", "completeness", "stale"], "sla_freshness_breach"),
    (["great_expectations", "ge ", "expectation", "ge_validate"], "ge_test_fail"),
    (["cdc", "debezium", "lag", "connector"], "cdc_lag_spike"),
    (["dbt", "not_null", "source_not_null", "accepted_values"], "dbt_test_fail"),
    (["dag", "task failed", "upstream_failed"], "dag_failure"),
]


def match_runbook(text: str) -> Optional[str]:
    """Heuristic: text → runbook key. Trả None nếu không match."""
    lower = text.lower()
    # Score mỗi runbook bằng số keywords match
    best_key, best_score = None, 0
    for keywords, key in KEYWORDS_TO_RUNBOOK:
        score = sum(1 for kw in keywords if kw.lower() in lower)
        if score > best_score:
            best_score, best_key = score, key
    return best_key if best_score > 0 else None


def format_runbook(key: str) -> str:
    """Format runbook → Telegram HTML message.

    Telegram parse_mode=HTML coi `<entity>`, `<table>` v.v. là start tags
    không hợp lệ → cần html.escape() mọi nội dung bên trong <pre> và <code>.
    """
    rb = RUNBOOKS.get(key)
    if not rb:
        return f"❌ Runbook <code>{html.escape(key)}</code> không tồn tại. Gõ /list để xem danh sách."

    lines = [
        f"📖 <b>{html.escape(rb['title'])}</b>",
        "",
        "<b>🔍 Triệu chứng:</b>",
    ]
    for s in rb["symptoms"]:
        lines.append(f"  • {html.escape(s)}")

    lines.append("\n<b>🩺 Diagnose (READ-ONLY):</b>")
    lines.append("<pre>")
    for cmd in rb["diagnose"]:
        lines.append(html.escape(cmd))
    lines.append("</pre>")

    lines.append("<b>🔧 Fix (cần review trước khi chạy):</b>")
    lines.append("<pre>")
    for cmd in rb["fix"]:
        lines.append(html.escape(cmd))
    lines.append("</pre>")

    lines.append(f"\n📚 <b>Reference:</b> <code>{html.escape(rb['reference'])}</code>")
    return "\n".join(lines)


def list_runbooks() -> str:
    """Liệt kê runbooks dạng Telegram message."""
    lines = ["📚 <b>Danh sách runbooks:</b>", ""]
    for key, rb in RUNBOOKS.items():
        lines.append(f"• <code>/runbook {key}</code> — {rb['title']}")
    lines.append("")
    lines.append("Hoặc dán alert text vào /diagnose — bot sẽ tự match.")
    return "\n".join(lines)
