"""
============================================================
Chaos Monkey for Data
============================================================
Mục đích: Inject lỗi vào data để TEST hệ thống observability.
         Đo MTTD (Mean Time To Detect).

6 scenarios:
    1. drop_rows         : Xóa random rows
    2. inject_nulls      : Inject NULL vào cột
    3. duplicate_rows    : Duplicate rows
    4. schema_drift      : Thêm cột mới
    5. semantic_drift    : Thêm giá trị enum mới
    6. freshness_break   : Không generate data (mô phỏng pipeline stuck)

Cách chạy:
    python chaos_monkey.py --scenario drop_rows --severity 0.05
    python chaos_monkey.py --scenario inject_nulls --column email --severity 0.10
============================================================
"""

import argparse
import random
import sys
from datetime import datetime

import psycopg2


SCENARIOS = [
    'drop_rows',
    'inject_nulls',
    'duplicate_rows',
    'schema_drift',
    'semantic_drift',
    'freshness_break',
]


def get_conn(host='localhost'):
    return psycopg2.connect(
        host=host, port=5432,
        user='postgres', password='postgres', database='warehouse'
    )


def drop_rows(conn, table: str, severity: float):
    """Xóa severity% rows ngẫu nhiên."""
    with conn.cursor() as cur:
        cur.execute(f"SELECT COUNT(*) FROM raw.{table}")
        total = cur.fetchone()[0]
        n_drop = int(total * severity)
        cur.execute(f"""
            DELETE FROM raw.{table}
            WHERE ctid IN (
                SELECT ctid FROM raw.{table}
                ORDER BY RANDOM() LIMIT {n_drop}
            )
        """)
    conn.commit()
    print(f"  [💀] Dropped {n_drop}/{total} rows from raw.{table}")


def inject_nulls(conn, table: str, column: str, severity: float):
    """Set severity% rows có cột = NULL."""
    with conn.cursor() as cur:
        cur.execute(f"SELECT COUNT(*) FROM raw.{table}")
        total = cur.fetchone()[0]
        n_null = int(total * severity)
        cur.execute(f"""
            UPDATE raw.{table}
            SET {column} = NULL
            WHERE ctid IN (
                SELECT ctid FROM raw.{table}
                ORDER BY RANDOM() LIMIT {n_null}
            )
        """)
    conn.commit()
    print(f"  [☠️] NULL'd {n_null}/{total} rows in raw.{table}.{column}")


def duplicate_rows(conn, table: str, severity: float):
    """Duplicate severity% rows (vi phạm unique)."""
    with conn.cursor() as cur:
        cur.execute(f"SELECT COUNT(*) FROM raw.{table}")
        total = cur.fetchone()[0]
        n_dup = max(1, int(total * severity))

        # Lấy max order_id rồi insert duplicate với new IDs (nhưng cùng user/product)
        if table == 'raw_orders':
            cur.execute("SELECT MAX(order_id) FROM raw.raw_orders")
            max_id = cur.fetchone()[0]
            cur.execute(f"""
                INSERT INTO raw.raw_orders
                    (order_id, user_id, product_id, quantity, amount,
                     status, payment_method, created_at)
                SELECT
                    {max_id} + ROW_NUMBER() OVER () AS order_id,
                    user_id, product_id, quantity, amount,
                    status, payment_method, created_at
                FROM raw.raw_orders
                ORDER BY RANDOM()
                LIMIT {n_dup}
            """)
    conn.commit()
    print(f"  [👯] Added {n_dup} duplicate rows to raw.{table}")


def schema_drift(conn, table: str):
    """Thêm cột mới (mô phỏng backend thêm field)."""
    with conn.cursor() as cur:
        cur.execute(f"""
            ALTER TABLE raw.{table}
            ADD COLUMN IF NOT EXISTS new_mystery_field VARCHAR(100)
        """)
    conn.commit()
    print(f"  [🌪️] Added column 'new_mystery_field' to raw.{table}")


def semantic_drift(conn, table: str):
    """Thêm giá trị enum mới mà downstream chưa handle."""
    with conn.cursor() as cur:
        if table == 'raw_orders':
            # Thêm status mới: partial_refund (không có trong accepted list)
            cur.execute("""
                UPDATE raw.raw_orders
                SET status = 'partial_refund'
                WHERE ctid IN (
                    SELECT ctid FROM raw.raw_orders
                    ORDER BY RANDOM() LIMIT 50
                )
            """)
    conn.commit()
    print(f"  [🧠] Injected 'partial_refund' status to 50 rows")


def freshness_break(conn, table: str):
    """Mô phỏng pipeline stuck — set ingested_at lùi 48h."""
    with conn.cursor() as cur:
        cur.execute(f"""
            UPDATE raw.{table}
            SET ingested_at = NOW() - INTERVAL '48 hours'
        """)
    conn.commit()
    print(f"  [🧊] Pushed ingested_at back 48h for raw.{table}")


# ============================================================
# Main
# ============================================================

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--scenario', choices=SCENARIOS, required=True)
    parser.add_argument('--table', default='raw_orders')
    parser.add_argument('--column', default='amount')
    parser.add_argument('--severity', type=float, default=0.05,
                        help='Phần trăm rows bị ảnh hưởng (0.0 - 1.0)')
    parser.add_argument('--host', default='localhost')
    parser.add_argument('--confirm', action='store_true',
                        help='Skip confirmation (nguy hiểm!)')
    args = parser.parse_args()

    print(f"""
╔════════════════════════════════════════════════════════╗
║   🐒 CHAOS MONKEY                                       ║
║   ─────────────────────────────────────────────────     ║
║   Scenario: {args.scenario:<42} ║
║   Table:    {args.table:<42} ║
║   Severity: {f'{args.severity * 100:.1f}%':<42} ║
║   Time:     {datetime.now().strftime('%Y-%m-%d %H:%M:%S'):<42} ║
╚════════════════════════════════════════════════════════╝
""")

    if not args.confirm:
        response = input("⚠️  Continue? Type 'yes' to confirm: ")
        if response.lower() != 'yes':
            print("Aborted.")
            sys.exit(0)

    inject_time = datetime.now()
    conn = get_conn(host=args.host)

    if args.scenario == 'drop_rows':
        drop_rows(conn, args.table, args.severity)
    elif args.scenario == 'inject_nulls':
        inject_nulls(conn, args.table, args.column, args.severity)
    elif args.scenario == 'duplicate_rows':
        duplicate_rows(conn, args.table, args.severity)
    elif args.scenario == 'schema_drift':
        schema_drift(conn, args.table)
    elif args.scenario == 'semantic_drift':
        semantic_drift(conn, args.table)
    elif args.scenario == 'freshness_break':
        freshness_break(conn, args.table)

    conn.close()

    print(f"""
[✅] Chaos injected at {inject_time.strftime('%H:%M:%S')}

NEXT STEPS:
  1. Wait for next pipeline run (etl_daily_orders DAG)
  2. Check Slack/Airflow for alerts
  3. Measure MTTD (time until detection)

To recover:
  - For drop_rows: re-run faker_shopvn.py
  - For schema_drift: DROP COLUMN
  - For semantic_drift: UPDATE rows back to valid status
""")


if __name__ == '__main__':
    main()
