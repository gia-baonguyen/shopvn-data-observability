"""
============================================================
Chaos Hourly DAG — Random fault injection mỗi giờ
============================================================
Logic:
  1. Skip nếu hourly_dag_enabled = false (manual override)
  2. Skip nếu working hours 08-18 UTC (safety)
  3. Pick random experiment + random duration 30-90s
  4. POST chaos-service /chaos/start
  5. Poll status đến completed/failed
  6. Fail DAG nếu recovery_s > 180 (page oncall)
============================================================
"""

import logging
import random
import time
from datetime import datetime, timedelta

import httpx
from airflow import DAG
from airflow.operators.python import PythonOperator

log = logging.getLogger("chaos_hourly")

CHAOS_URL = "http://chaos-service:8080"
CHAOS_LIST = [
    "postgres_slow",
    "kafka_pause_consumer",
    "mysql_kill_connections",
    "cdc_consumer_crash",
    "faker_pause",
    # network_lag không include — cần NET_ADMIN cap, có thể fail silent
]


def should_skip_now() -> tuple:
    """Return (skip: bool, reason: str)."""
    now = datetime.utcnow()
    # Skip working hours 08:00-18:00 UTC
    if 8 <= now.hour < 18:
        return True, f"working hours UTC ({now.hour}h)"

    # Check control flag qua chaos service
    try:
        r = httpx.get(f"{CHAOS_URL}/chaos/control", timeout=5)
        if r.status_code == 200 and not r.json().get("enabled", False):
            return True, "hourly_dag_enabled=false in audit.chaos_control"
    except Exception as e:
        log.warning("Failed to check control flag: %s", e)
        # Don't skip on flag-check failure — chaos engineering principle
    return False, ""


def trigger_random_experiment(**context):
    skip, reason = should_skip_now()
    if skip:
        log.info("Skipping chaos: %s", reason)
        # Push xcom để task chính skip
        context["ti"].xcom_push(key="skipped", value=reason)
        return f"SKIPPED: {reason}"

    experiment = random.choice(CHAOS_LIST)
    duration = random.randint(30, 90)
    payload = {
        "experiment": experiment,
        "duration_seconds": duration,
        "triggered_by": "scheduled:chaos_hourly",
        "notes": f"Auto-triggered by chaos_hourly DAG at {datetime.utcnow().isoformat()}",
    }
    log.info("Triggering: %s for %ds", experiment, duration)

    r = httpx.post(f"{CHAOS_URL}/chaos/start", json=payload, timeout=10)
    if r.status_code == 409:
        log.info("Another experiment running — skip")
        return "SKIPPED: concurrent experiment"
    r.raise_for_status()
    chaos_id = r.json()["chaos_id"]
    context["ti"].xcom_push(key="chaos_id", value=chaos_id)
    context["ti"].xcom_push(key="duration", value=duration)
    return f"started chaos_id={chaos_id}"


def wait_for_completion(**context):
    chaos_id = context["ti"].xcom_pull(key="chaos_id")
    duration = context["ti"].xcom_pull(key="duration") or 60
    if not chaos_id:
        log.info("No chaos_id — was skipped")
        return "no-op"

    # Wait duration + 30s buffer
    deadline = time.time() + duration + 30
    while time.time() < deadline:
        try:
            r = httpx.get(f"{CHAOS_URL}/chaos/status/{chaos_id}", timeout=5)
            if r.status_code == 200:
                d = r.json()
                if d["status"] in ("completed", "failed"):
                    log.info("Chaos %d %s", chaos_id, d["status"])
                    recovery = d.get("recovery_s") or 9999
                    if recovery > 180:
                        raise RuntimeError(
                            f"Chaos {chaos_id} took {recovery}s to recover — exceed 180s SLA"
                        )
                    if d["status"] == "failed":
                        raise RuntimeError(f"Chaos {chaos_id} failed: {d.get('notes','?')}")
                    return f"chaos_id={chaos_id} recovery={recovery}s observations={d.get('observations',{})}"
        except RuntimeError:
            raise
        except Exception as e:
            log.warning("Poll error: %s", e)
        time.sleep(10)

    raise TimeoutError(f"Chaos {chaos_id} did not complete within deadline")


default_args = {
    "owner": "sre-team",
    "depends_on_past": False,
    "retries": 0,
    "email_on_failure": False,
}

with DAG(
    dag_id="chaos_hourly",
    default_args=default_args,
    description="Random chaos experiment mỗi giờ (skip working hours)",
    schedule="0 * * * *",
    start_date=datetime(2026, 6, 19),
    catchup=False,
    tags=["chaos", "sre", "resilience"],
    max_active_runs=1,
) as dag:

    trigger = PythonOperator(
        task_id="trigger_random_experiment",
        python_callable=trigger_random_experiment,
    )

    observe = PythonOperator(
        task_id="wait_for_completion",
        python_callable=wait_for_completion,
    )

    trigger >> observe
