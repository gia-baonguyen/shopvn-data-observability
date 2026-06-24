"""
============================================================
DAG: contracts_sla_check
============================================================
Mỗi 6 giờ:
  1. Đọc tất cả contracts/*.yml
  2. Cho mỗi contract, đo SLA thực tế:
     - Freshness: NOW - MAX(ingested_at) ở warehouse
     - Completeness: COUNT(warehouse) / COUNT(MySQL OLTP)
  3. So sánh với target trong contract.sla
  4. Nếu vi phạm → Telegram alert

Schedule: 0 */6 * * *
============================================================
"""

import json
import os
import sys
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

from airflow import DAG
from airflow.operators.python import PythonOperator

# Add /opt/airflow vào path để import tools.contracts
sys.path.insert(0, "/opt/airflow")


def check_all_contracts_sla(**context):
    """Main task: load contracts, đo SLA, alert nếu vi phạm."""
    from tools.contracts.loader import find_all_contracts, load_contract
    from airflow.providers.postgres.hooks.postgres import PostgresHook
    import pymysql

    contracts_dir = Path("/opt/airflow/contracts")
    paths = find_all_contracts(contracts_dir)
    contracts = [load_contract(p) for p in paths]

    print(f"[*] Checking SLA cho {len(contracts)} contracts")

    pg_hook = PostgresHook(postgres_conn_id="warehouse")
    pg_conn = pg_hook.get_conn()

    mysql_conn = pymysql.connect(
        host="mysql", port=3306, user="app", password="app",
        database="shopvn_app",
    )

    violations = []

    for c in contracts:
        name = c.metadata.name
        wh_table = f"raw.raw_{name}"
        oltp_table = c.producer.table

        # 1. Freshness check
        if c.sla.freshness_minutes is not None:
            with pg_conn.cursor() as cur:
                cur.execute(
                    f"SELECT EXTRACT(EPOCH FROM (NOW() - MAX(ingested_at))) / 60 FROM {wh_table}"
                )
                row = cur.fetchone()
                actual_min = row[0] if row and row[0] is not None else 999_999
            target = c.sla.freshness_minutes
            if actual_min > target:
                violations.append({
                    "contract": name,
                    "metric": "freshness",
                    "target": f"{target}m",
                    "actual": f"{actual_min:.1f}m",
                    "severity": "error",
                })

        # 2. Completeness check
        if c.sla.completeness_pct is not None:
            with mysql_conn.cursor() as cur:
                cur.execute(f"SELECT COUNT(*) FROM {oltp_table}")
                oltp_count = cur.fetchone()[0]
            with pg_conn.cursor() as cur:
                # Count rows mà PK match với MySQL — đơn giản dùng total count để demo
                cur.execute(f"SELECT COUNT(*) FROM {wh_table}")
                wh_count = cur.fetchone()[0]
            if oltp_count > 0:
                actual_pct = 100.0 * min(wh_count, oltp_count) / oltp_count
                target = c.sla.completeness_pct
                if actual_pct < target:
                    violations.append({
                        "contract": name,
                        "metric": "completeness",
                        "target": f"{target}%",
                        "actual": f"{actual_pct:.2f}% ({wh_count}/{oltp_count})",
                        "severity": "warn",
                    })

    pg_conn.close()
    mysql_conn.close()

    # Report
    print(f"\n[*] Checked {len(contracts)} contracts → {len(violations)} violations")
    for v in violations:
        print(f"  ✗ {v['contract']}: {v['metric']} target={v['target']} actual={v['actual']}")

    # Notify Telegram nếu có violations
    if violations:
        msg_lines = ["🚨 <b>Contract SLA Violations</b>", ""]
        for v in violations:
            msg_lines.append(
                f"❌ <code>{v['contract']}</code> — {v['metric']}: "
                f"target={v['target']}, actual={v['actual']}"
            )
        msg = "\n".join(msg_lines)
        try:
            payload = json.dumps({"text": msg}).encode("utf-8")
            req = urllib.request.Request(
                "http://telegram-bridge:8080/custom",
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            urllib.request.urlopen(req, timeout=5)
            print(f"[✓] Telegram alert sent ({len(violations)} violations)")
        except Exception as e:
            print(f"[!] Telegram failed: {e}")

        # Fail task nếu có ERROR severity
        if any(v["severity"] == "error" for v in violations):
            raise RuntimeError(
                f"{len(violations)} SLA violations ({sum(1 for v in violations if v['severity']=='error')} errors)"
            )
    else:
        print("[✓] All contracts within SLA")


with DAG(
    dag_id="contracts_sla_check",
    description="Đo SLA actual vs target từ Data Contracts, alert nếu vi phạm",
    schedule="0 */6 * * *",   # mỗi 6 giờ
    start_date=datetime(2026, 6, 1),
    catchup=False,
    max_active_runs=1,
    tags=["shopvn", "contracts", "sla"],
) as dag:

    check_sla = PythonOperator(
        task_id="check_all_contracts_sla",
        python_callable=check_all_contracts_sla,
    )
