"""
============================================================
CDC Latency Test — đo MTTR replication MySQL → PostgreSQL
============================================================
Workflow:
  1. INSERT 1 order vào MySQL với marker timestamp
  2. Poll PostgreSQL warehouse 50ms/lần để check row appear
  3. Measure latency = time_appeared - time_inserted
  4. Repeat N lần, in p50/p95/p99

Yêu cầu: CDC consumer phải chạy background (continuous mode).
============================================================
"""

import argparse
import sys
import time
from datetime import datetime

import pymysql
import psycopg2


def get_mysql():
    return pymysql.connect(host='localhost', port=3306,
                            user='app', password='app',
                            database='shopvn_app', autocommit=True)


def get_pg():
    return psycopg2.connect(host='localhost', port=5432,
                             user='postgres', password='postgres',
                             database='warehouse')


def get_max_ids(mysql_conn):
    with mysql_conn.cursor() as cur:
        cur.execute("SELECT MAX(user_id), MAX(product_id), MAX(order_id) FROM users, products, orders")
        # cross join nguy hiểm — dùng riêng
    with mysql_conn.cursor() as cur:
        cur.execute("SELECT MAX(user_id) FROM users")
        u = cur.fetchone()[0]
        cur.execute("SELECT MAX(product_id) FROM products")
        p = cur.fetchone()[0]
        cur.execute("SELECT MAX(order_id) FROM orders")
        o = cur.fetchone()[0]
    return u, p, o


def run_one_test(mysql_conn, pg_conn, next_order_id, user_id, product_id,
                 timeout_seconds: float = 30.0):
    """Insert 1 order, poll until appear ở warehouse, return latency."""
    # Insert vào MySQL
    insert_ts = time.time()
    with mysql_conn.cursor() as cur:
        cur.execute(
            """INSERT INTO orders (order_id, user_id, product_id, quantity, amount,
                                    status, payment_method)
               VALUES (%s, %s, %s, 1, 99999.00, 'pending', 'cod')""",
            (next_order_id, user_id, product_id)
        )

    # Poll warehouse
    deadline = insert_ts + timeout_seconds
    while time.time() < deadline:
        with pg_conn.cursor() as cur:
            cur.execute("SELECT 1 FROM raw.raw_orders WHERE order_id = %s", (next_order_id,))
            row = cur.fetchone()
        if row:
            return (time.time() - insert_ts) * 1000  # ms
        time.sleep(0.05)
    return None  # timeout


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--iterations', type=int, default=10)
    parser.add_argument('--timeout', type=float, default=30.0,
                        help='Max wait seconds per test')
    args = parser.parse_args()

    mysql_conn = get_mysql()
    pg_conn = get_pg()

    max_user, max_product, max_order = get_max_ids(mysql_conn)
    print(f"[*] MySQL state: users={max_user}, products={max_product}, orders={max_order}")
    print(f"[*] Running {args.iterations} latency tests...")
    print()

    latencies = []
    timeouts = 0

    for i in range(args.iterations):
        order_id = max_order + i + 1
        print(f"  [{i+1}/{args.iterations}] Inserting order_id={order_id}...", end=' ', flush=True)
        latency = run_one_test(mysql_conn, pg_conn, order_id, max_user, max_product,
                                timeout_seconds=args.timeout)
        if latency is None:
            print(f"TIMEOUT after {args.timeout}s")
            timeouts += 1
        else:
            print(f"{latency:.0f} ms")
            latencies.append(latency)

    mysql_conn.close()
    pg_conn.close()

    print()
    print(f"=== RESULTS ===")
    print(f"  Total runs: {args.iterations}")
    print(f"  Successful: {len(latencies)}")
    print(f"  Timeouts:   {timeouts}")
    if latencies:
        latencies.sort()
        n = len(latencies)
        p50 = latencies[n // 2]
        p95 = latencies[min(int(n * 0.95), n - 1)]
        p99 = latencies[min(int(n * 0.99), n - 1)]
        print(f"  Min:        {min(latencies):.0f} ms")
        print(f"  Avg:        {sum(latencies)/n:.0f} ms")
        print(f"  p50:        {p50:.0f} ms")
        print(f"  p95:        {p95:.0f} ms")
        print(f"  p99:        {p99:.0f} ms")
        print(f"  Max:        {max(latencies):.0f} ms")


if __name__ == '__main__':
    main()
