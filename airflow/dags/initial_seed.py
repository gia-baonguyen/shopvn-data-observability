"""
============================================================
DAG: initial_seed
============================================================
DAG này chỉ chạy 1 lần để seed dữ liệu lịch sử ban đầu.
Sau khi chạy xong, có thể disable.

Trigger thủ công từ Airflow UI:
    DAGs → initial_seed → Trigger DAG
============================================================
"""

from datetime import datetime

from airflow import DAG
from airflow.operators.python import PythonOperator


def seed_historical_data(**context):
    """Sinh users + products + 30 ngày orders."""
    import subprocess
    result = subprocess.run(
        [
            'python', '/opt/airflow/data_generator/faker_shopvn.py',
            '--users', '1000',
            '--products', '200',
            '--orders-per-day', '500',
            '--days', '30',
            '--host', 'postgres',
        ],
        capture_output=True, text=True
    )
    print("STDOUT:", result.stdout)
    print("STDERR:", result.stderr)
    if result.returncode != 0:
        raise RuntimeError(f"Seed failed: {result.stderr}")


with DAG(
    dag_id='initial_seed',
    description='Seed dữ liệu lịch sử ban đầu cho ShopVN (chạy 1 lần)',
    schedule=None,  # Manual trigger only
    start_date=datetime(2026, 1, 1),
    catchup=False,
    tags=['shopvn', 'setup', 'one-time'],
) as dag:

    seed = PythonOperator(
        task_id='seed_historical_data',
        python_callable=seed_historical_data,
    )
