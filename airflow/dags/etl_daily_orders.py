"""
============================================================
DAG: etl_daily_orders (V2 — Real GE + Telegram + Kafka)
============================================================
Pipeline chính của ShopVN — chạy mỗi đêm 2h sáng.

Workflow (8 tasks):
    1. generate_data        : Sinh data giả lập cho hôm qua
    2. consume_kafka_events : Đọc events từ Kafka → INSERT raw.raw_events
    3. dbt_run_staging      : Build staging models
    4. dbt_test_staging     : Test staging models
    5. dbt_run_marts        : Build marts models
    6. dbt_test_marts       : Test marts models
    7. ge_validate          : Real Great Expectations checkpoint (3 suites)
    8. log_success          : Log vào metadata + notify Telegram

ALERTING:
- Task fail → on_failure_callback → Telegram bridge → bot tin nhắn
- DAG success → log_success → notify Telegram

OpenLineage tự động emit events qua provider plugin → Marquez.
============================================================
"""

from datetime import datetime, timedelta

from airflow import DAG
from airflow.lineage.entities import Table
from airflow.operators.bash import BashOperator
from airflow.operators.python import PythonOperator
from airflow.providers.postgres.hooks.postgres import PostgresHook


# ============================================================
# OpenLineage Table entities — datasets cho Marquez graph
# ============================================================
# Định nghĩa 1 lần để tất cả tasks tham chiếu. inlets/outlets
# sẽ được OpenLineage extractor convert thành lineage events
# với input/output datasets → Marquez vẽ graph với edges.
# ============================================================

def _t(schema: str, name: str) -> Table:
    """Tạo Table entity cho PostgreSQL warehouse."""
    return Table(database="warehouse", cluster="postgres", name=f"{schema}.{name}")

# Raw layer (bronze) — produced by ingestion tasks
RAW_ORDERS   = _t("raw", "raw_orders")
RAW_USERS    = _t("raw", "raw_users")
RAW_PRODUCTS = _t("raw", "raw_products")
RAW_EVENTS   = _t("raw", "raw_events")

# Staging layer (silver) — produced by dbt staging
STG_ORDERS   = _t("marts_staging", "stg_orders")
STG_USERS    = _t("marts_staging", "stg_users")
STG_PRODUCTS = _t("marts_staging", "stg_products")

# Marts layer (gold) — produced by dbt marts
DIM_USERS    = _t("marts_marts", "dim_users")
FCT_ORDERS   = _t("marts_marts", "fct_orders")
MART_REVENUE = _t("marts_marts", "mart_revenue_daily")

# Metadata
PIPELINE_RUNS = _t("metadata", "pipeline_runs")

# External Kafka topic
KAFKA_EVENTS_TOPIC = Table(
    database="shopvn.events", cluster="kafka:9094", name="shopvn.events"
)

# ============================================================
# Telegram notification helpers
# ============================================================

TELEGRAM_BRIDGE_URL = 'http://telegram-bridge:8080'


def notify_telegram(payload: dict):
    """Gửi notification tới Telegram bridge.

    Bridge sẽ tự forward tới Telegram bot (hoặc skip nếu chưa config).
    Không raise exception nếu bridge down — alert là best-effort.
    """
    try:
        import requests
        requests.post(
            f'{TELEGRAM_BRIDGE_URL}/airflow',
            json=payload,
            timeout=5,
        )
    except Exception as e:
        print(f"[WARN] Telegram notify failed: {e}")


def task_failure_callback(context):
    """Airflow gọi callback này khi task FAIL."""
    ti = context.get('task_instance')
    notify_telegram({
        'dag_id': context['dag'].dag_id,
        'task_id': ti.task_id,
        'run_id': context['run_id'],
        'state': 'failed',
        'log_url': ti.log_url if ti else '',
        'message': f"Task {ti.task_id} failed in DAG {context['dag'].dag_id}",
    })


def dag_success_callback(context):
    """Airflow gọi khi DAG SUCCESS."""
    notify_telegram({
        'dag_id': context['dag'].dag_id,
        'run_id': context['run_id'],
        'state': 'success',
        'message': f"✅ Pipeline {context['dag'].dag_id} completed successfully",
    })


# ============================================================
# Default args
# ============================================================

default_args = {
    'owner': 'data-team',
    'depends_on_past': False,
    'email_on_failure': False,
    'email_on_retry': False,
    'retries': 1,
    'retry_delay': timedelta(minutes=5),
    'on_failure_callback': task_failure_callback,
}


# ============================================================
# Task callables
# ============================================================

def generate_daily_data(**context):
    """Task 1: Mô phỏng app INSERT 500 orders vào MySQL OLTP.

    Debezium tự CDC sang Kafka → consumer task replicate sang
    PostgreSQL warehouse. Đây là pattern production thực tế:
    app team own OLTP, data team own warehouse.
    """
    import subprocess
    result = subprocess.run(
        ['python', '/opt/airflow/data_generator/faker_mysql.py',
         '--host', 'mysql', '--orders', '500'],
        capture_output=True, text=True
    )
    print("STDOUT:", result.stdout)
    print("STDERR:", result.stderr)
    if result.returncode != 0:
        raise RuntimeError(f"MySQL insert failed: {result.stderr}")


def validate_contracts(**context):
    """Task: Validate tất cả Data Contracts vs MySQL OLTP.

    Chạy `python -m tools.contracts.validate --all`. Fail DAG nếu:
    - YAML invalid
    - Column drift giữa contract vs MySQL schema
    """
    import subprocess
    result = subprocess.run(
        ['python', '-m', 'tools.contracts.validate', '--all',
         '--mysql-host', 'mysql',
         '--mysql-user', 'app',
         '--mysql-password', 'app',
         '--skip-registry'],   # SR check là warn-only ở DAG
        cwd='/opt/airflow',
        capture_output=True, text=True
    )
    print("STDOUT:", result.stdout)
    print("STDERR:", result.stderr)
    if result.returncode != 0:
        raise RuntimeError("Contract validation FAILED. Xem stdout above.")


def replicate_cdc_to_warehouse(**context):
    """Task 1b: Consume Debezium CDC events từ Kafka → upsert PostgreSQL warehouse.

    Xử lý 3 topics: users, products, orders.
    Idempotent qua ON CONFLICT DO UPDATE.
    """
    import subprocess
    result = subprocess.run(
        ['python', '/opt/airflow/data_generator/cdc_consumer_mysql.py',
         '--bootstrap', 'kafka:9094',
         '--pg-host', 'postgres',
         '--max-messages', '50000',
         '--timeout', '20'],
        capture_output=True, text=True
    )
    print("STDOUT:", result.stdout)
    print("STDERR:", result.stderr)
    # Không raise nếu chưa có data — CDC có thể chạy ngay khi DAG chưa generate
    if result.returncode != 0:
        print("[WARN] CDC consumer returned non-zero — continuing")


def consume_kafka_events(**context):
    """Task 2: Đọc Avro events từ Kafka → deserialize qua Schema Registry → INSERT raw.raw_events.

    Dùng kafka_consumer_avro.py (Level 4) — schema enforcement đã làm ở producer,
    consumer chỉ cần deserialize + INSERT.
    """
    import subprocess
    result = subprocess.run(
        ['python', '/opt/airflow/data_generator/kafka_consumer_avro.py',
         '--bootstrap', 'kafka:9094',
         '--schema-registry', 'http://schema-registry:8081',
         '--host', 'postgres',
         '--max-messages', '10000',
         '--timeout', '20'],
        capture_output=True, text=True
    )
    print("STDOUT:", result.stdout)
    print("STDERR:", result.stderr)
    if result.returncode != 0:
        print("[WARN] Kafka consume returned non-zero — continuing")


def run_real_ge(**context):
    """Task 7: Chạy real Great Expectations runner script.

    Runner sẽ:
    - Tạo EphemeralDataContext
    - Load 3 suites (stg_orders, stg_users, raw_events)
    - Validate trên 3 bảng raw.*
    - Exit 0 = pass, 1 = fail
    """
    import subprocess
    result = subprocess.run(
        ['python', '/opt/airflow/great_expectations/runner.py'],
        capture_output=True, text=True
    )
    print("STDOUT:", result.stdout)
    print("STDERR:", result.stderr)
    if result.returncode != 0:
        raise RuntimeError(
            f"Great Expectations validation FAILED.\n{result.stdout[-2000:]}"
        )


def log_and_notify_success(**context):
    """Task 8: Log vào DB + gửi Telegram success notification."""
    hook = PostgresHook(postgres_conn_id='warehouse')
    hook.run(
        """INSERT INTO metadata.pipeline_runs
           (pipeline_name, status, started_at, ended_at)
           VALUES (%s, %s, %s, %s)""",
        parameters=(
            context['dag'].dag_id,
            'success',
            context['data_interval_start'],
            datetime.now(),
        ),
    )
    dag_success_callback(context)


# ============================================================
# DAG definition
# ============================================================

with DAG(
    dag_id='etl_daily_orders',
    default_args=default_args,
    description='ShopVN ETL với Real GE + Telegram + Kafka',
    schedule='0 2 * * *',
    start_date=datetime(2026, 6, 1),
    catchup=False,
    max_active_runs=1,
    tags=['shopvn', 'etl', 'daily', 'kafka', 'ge'],
) as dag:

    # === MySQL OLTP source (mô phỏng app backend) ===
    MYSQL_ORDERS = Table(database="shopvn_app", cluster="mysql", name="orders")
    MYSQL_USERS = Table(database="shopvn_app", cluster="mysql", name="users")
    MYSQL_PRODUCTS = Table(database="shopvn_app", cluster="mysql", name="products")

    # CDC Kafka topics
    CDC_ORDERS_TOPIC = Table(database="shopvn", cluster="kafka:9094",
                              name="shopvn.shopvn_app.orders")

    # === Task 1: Generate data INTO MySQL OLTP ===
    # App backend insert vào source DB
    generate_data = PythonOperator(
        task_id='generate_data',
        python_callable=generate_daily_data,
        outlets=[MYSQL_ORDERS],
    )

    # === Task 1b: CDC replication MySQL → warehouse ===
    # Debezium đã capture binlog vào Kafka, task này consume + upsert
    cdc_replicate = PythonOperator(
        task_id='cdc_replicate_to_warehouse',
        python_callable=replicate_cdc_to_warehouse,
        inlets=[MYSQL_ORDERS, MYSQL_USERS, MYSQL_PRODUCTS, CDC_ORDERS_TOPIC],
        outlets=[RAW_ORDERS, RAW_USERS, RAW_PRODUCTS],
    )

    # === Task 1c: Validate Data Contracts ===
    # Cross-check contracts/*.yml vs MySQL schema thực tế
    # Fail nếu drift hoặc invalid contract
    validate_contracts_task = PythonOperator(
        task_id='validate_contracts',
        python_callable=validate_contracts,
    )

    # === Task 2: Consume Kafka clickstream events (giữ nguyên từ V2) ===
    consume_kafka = PythonOperator(
        task_id='consume_kafka_events',
        python_callable=consume_kafka_events,
        inlets=[KAFKA_EVENTS_TOPIC],
        outlets=[RAW_EVENTS],
    )

    # === dbt env ===
    dbt_env = {
        'DBT_PROFILES_DIR': '/opt/airflow/dbt',
        'DBT_LOG_PATH': '/tmp/dbt_logs',
        'DBT_TARGET_PATH': '/tmp/dbt_target',
    }

    # === Task 3: dbt run staging ===
    # CONSUMES: raw.* tables
    # PRODUCES: marts_staging.stg_* views
    dbt_run_staging = BashOperator(
        task_id='dbt_run_staging',
        bash_command='cd /opt/airflow/dbt && dbt run --select staging',
        env=dbt_env, append_env=True,
        inlets=[RAW_ORDERS, RAW_USERS, RAW_PRODUCTS],
        outlets=[STG_ORDERS, STG_USERS, STG_PRODUCTS],
    )

    # === Task 4: dbt test staging (validate, không produce dataset) ===
    dbt_test_staging = BashOperator(
        task_id='dbt_test_staging',
        bash_command='cd /opt/airflow/dbt && dbt test --select staging',
        env=dbt_env, append_env=True,
        inlets=[STG_ORDERS, STG_USERS, STG_PRODUCTS],
    )

    # === Task 5: dbt run marts ===
    # CONSUMES: marts_staging.stg_*
    # PRODUCES: marts_marts.* (gold layer)
    dbt_run_marts = BashOperator(
        task_id='dbt_run_marts',
        bash_command='cd /opt/airflow/dbt && dbt run --select marts',
        env=dbt_env, append_env=True,
        inlets=[STG_ORDERS, STG_USERS, STG_PRODUCTS],
        outlets=[DIM_USERS, FCT_ORDERS, MART_REVENUE],
    )

    # === Task 6: dbt test marts ===
    dbt_test_marts = BashOperator(
        task_id='dbt_test_marts',
        bash_command='cd /opt/airflow/dbt && dbt test --select marts',
        env=dbt_env, append_env=True,
        inlets=[DIM_USERS, FCT_ORDERS, MART_REVENUE],
    )

    # === Task 7: Real GE validation ===
    # CONSUMES: raw + marts tables (kiểm tra chất lượng xuyên layer)
    ge_validate = PythonOperator(
        task_id='ge_validate',
        python_callable=run_real_ge,
        inlets=[RAW_ORDERS, RAW_USERS, RAW_EVENTS, STG_ORDERS, MART_REVENUE],
    )

    # === Task 8: Log success + notify ===
    # PRODUCES: metadata.pipeline_runs (audit log)
    log_success = PythonOperator(
        task_id='log_success',
        python_callable=log_and_notify_success,
        trigger_rule='all_success',
        inlets=[MART_REVENUE],
        outlets=[PIPELINE_RUNS],
    )

    # ============================================================
    # Dependencies
    # ============================================================
    # Flow mới với Data Contracts:
    #   generate_data (MySQL INSERT)
    #         ↓
    #   cdc_replicate (Debezium events → Postgres warehouse)
    #         ↓
    #   validate_contracts (cross-check contracts vs MySQL)
    #         ↓
    #   dbt_run_staging
    #
    # consume_kafka (clickstream) chạy song song
    generate_data >> cdc_replicate >> validate_contracts_task
    [validate_contracts_task, consume_kafka] >> dbt_run_staging
    (
        dbt_run_staging
        >> dbt_test_staging
        >> dbt_run_marts
        >> dbt_test_marts
        >> ge_validate
        >> log_success
    )
