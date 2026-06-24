"""
============================================================
CDC Consumer — Debezium MySQL events → PostgreSQL warehouse
============================================================
Đọc CDC events từ 3 Kafka topics:
  - shopvn.shopvn_app.users
  - shopvn.shopvn_app.products
  - shopvn.shopvn_app.orders

Mỗi event có format (đã transform bằng unwrap SMT):
  {
    "user_id": 1, "email": "...", ...,
    "__op": "c" | "u" | "d" | "r",      # operation type
    "__source_ts_ms": 1234567890,
    "__source_table": "orders",
    "__deleted": "true" | "false"
  }

Mapping → PostgreSQL warehouse:
  users    → raw.raw_users
  products → raw.raw_products
  orders   → raw.raw_orders

UPSERT semantics: ON CONFLICT DO UPDATE (idempotent replay-safe).

Cách chạy:
    python cdc_consumer_mysql.py
    python cdc_consumer_mysql.py --max-messages 10000 --timeout 30
============================================================
"""

import argparse
import json
import sys
import time
from typing import Dict, List

import psycopg2
from kafka import KafkaConsumer
from psycopg2.extras import execute_batch

CONSUMER_GROUP = 'shopvn-cdc-warehouse'

TOPICS = [
    'shopvn.shopvn_app.users',
    'shopvn.shopvn_app.products',
    'shopvn.shopvn_app.orders',
]

# Map topic → (target_schema, target_table, primary_key, upsert_sql_template)
UPSERT_SQL = {
    'shopvn.shopvn_app.users': (
        "raw.raw_users",
        "user_id",
        """
        INSERT INTO raw.raw_users
            (user_id, email, full_name, phone, country, tier, created_at, updated_at, ingested_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, NOW())
        ON CONFLICT (user_id) DO UPDATE SET
            email = EXCLUDED.email,
            full_name = EXCLUDED.full_name,
            phone = EXCLUDED.phone,
            country = EXCLUDED.country,
            tier = EXCLUDED.tier,
            updated_at = EXCLUDED.updated_at,
            ingested_at = NOW()
        """
    ),
    'shopvn.shopvn_app.products': (
        "raw.raw_products",
        "product_id",
        """
        INSERT INTO raw.raw_products
            (product_id, name, category, price, stock, created_at, updated_at, ingested_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, NOW())
        ON CONFLICT (product_id) DO UPDATE SET
            name = EXCLUDED.name,
            category = EXCLUDED.category,
            price = EXCLUDED.price,
            stock = EXCLUDED.stock,
            updated_at = EXCLUDED.updated_at,
            ingested_at = NOW()
        """
    ),
    'shopvn.shopvn_app.orders': (
        "raw.raw_orders",
        "order_id",
        """
        INSERT INTO raw.raw_orders
            (order_id, user_id, product_id, quantity, amount, status,
             payment_method, created_at, updated_at, ingested_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
        ON CONFLICT (order_id) DO UPDATE SET
            user_id = EXCLUDED.user_id,
            product_id = EXCLUDED.product_id,
            quantity = EXCLUDED.quantity,
            amount = EXCLUDED.amount,
            status = EXCLUDED.status,
            payment_method = EXCLUDED.payment_method,
            updated_at = EXCLUDED.updated_at,
            ingested_at = NOW()
        """
    ),
}


def get_pg_connection(host='postgres'):
    return psycopg2.connect(
        host=host, port=5432,
        user='postgres', password='postgres',
        database='warehouse',
    )


def parse_ts(ms):
    """Convert ms timestamp → datetime."""
    if ms is None:
        return None
    if isinstance(ms, str):
        try:
            ms = int(ms)
        except ValueError:
            return ms
    try:
        from datetime import datetime
        return datetime.utcfromtimestamp(ms / 1000.0)
    except Exception:
        return None


def row_from_event(topic: str, event: dict) -> tuple:
    """Convert Debezium event → tuple cho INSERT.

    updated_at fallback xuống created_at nếu event không có (rows chưa từng update).
    """
    if topic.endswith('.users'):
        return (
            event['user_id'],
            event.get('email'),
            event.get('full_name'),
            event.get('phone'),
            event.get('country'),
            event.get('tier'),
            parse_ts(event.get('created_at')),
            parse_ts(event.get('updated_at') or event.get('created_at')),
        )
    if topic.endswith('.products'):
        return (
            event['product_id'],
            event.get('name'),
            event.get('category'),
            event.get('price'),
            event.get('stock'),
            parse_ts(event.get('created_at')),
            parse_ts(event.get('updated_at') or event.get('created_at')),
        )
    if topic.endswith('.orders'):
        return (
            event['order_id'],
            event.get('user_id'),
            event.get('product_id'),
            event.get('quantity'),
            event.get('amount'),
            event.get('status'),
            event.get('payment_method'),
            parse_ts(event.get('created_at')),
            parse_ts(event.get('updated_at') or event.get('created_at')),
        )
    raise ValueError(f"Unknown topic: {topic}")


def handle_delete(conn, topic: str, event: dict):
    """Mark deleted hoặc DELETE từ warehouse."""
    target_table, pk, _ = UPSERT_SQL[topic]
    pk_value = event.get(pk)
    if pk_value is None:
        return
    with conn.cursor() as cur:
        cur.execute(f"DELETE FROM {target_table} WHERE {pk} = %s", (pk_value,))
    conn.commit()


def consume_loop(bootstrap, pg_host, max_messages, timeout):
    print(f"[*] Connecting Kafka {bootstrap} + PostgreSQL {pg_host}...")
    consumer = KafkaConsumer(
        *TOPICS,
        bootstrap_servers=bootstrap,
        group_id=CONSUMER_GROUP,
        auto_offset_reset='earliest',
        enable_auto_commit=False,
        value_deserializer=lambda v: json.loads(v.decode('utf-8')) if v else None,
        consumer_timeout_ms=timeout * 1000,
    )
    conn = get_pg_connection(host=pg_host)

    batches: Dict[str, List[tuple]] = {t: [] for t in TOPICS}
    stats = {'insert': 0, 'update': 0, 'delete': 0, 'snapshot': 0,
             'skipped': 0, 'errors': 0}

    def flush_batch(topic: str):
        if not batches[topic]:
            return
        _, _, sql = UPSERT_SQL[topic]
        n_rows = len(batches[topic])
        try:
            with conn.cursor() as cur:
                execute_batch(cur, sql, batches[topic], page_size=200)
            conn.commit()
            print(f"  [{topic.split('.')[-1]:9s}] flushed {n_rows} rows")
            batches[topic] = []
            # Emit OpenLineage event (best-effort)
            try:
                import sys
                sys.path.insert(0, '/opt/airflow')  # khi chạy trong Airflow container
                from tools.lineage.emit_cdc import emit_cdc_flush
                emit_cdc_flush(topic, n_rows, batch_id=f"batch-{int(time.time())}")
            except Exception as le:
                pass  # silent — lineage không được block CDC flow
        except Exception as e:
            conn.rollback()
            stats['errors'] += n_rows
            print(f"  [!] Flush error on {topic}: {e}")
            batches[topic] = []

    try:
        for msg in consumer:
            if msg.value is None:
                stats['skipped'] += 1
                continue

            event = msg.value
            op = event.get('__op', 'r')   # r=snapshot, c=create, u=update, d=delete
            deleted = event.get('__deleted', 'false') == 'true'

            if op == 'd' or deleted:
                handle_delete(conn, msg.topic, event)
                stats['delete'] += 1
                continue

            try:
                row = row_from_event(msg.topic, event)
                batches[msg.topic].append(row)

                if op == 'r':
                    stats['snapshot'] += 1
                elif op == 'c':
                    stats['insert'] += 1
                elif op == 'u':
                    stats['update'] += 1
            except Exception as e:
                stats['errors'] += 1
                print(f"  [!] Parse error: {e} — event: {event}")

            # Flush nếu batch đủ lớn
            for t in TOPICS:
                if len(batches[t]) >= 200:
                    flush_batch(t)

            if sum(stats[k] for k in ('insert', 'update', 'delete', 'snapshot')) >= max_messages:
                break

            consumer.commit()
    except StopIteration:
        pass
    finally:
        # Flush remaining
        for t in TOPICS:
            flush_batch(t)
        consumer.commit()
        consumer.close()
        conn.close()

    total = sum(stats[k] for k in ('insert', 'update', 'delete', 'snapshot'))
    print(f"\n[✓] Done. Total processed: {total}")
    print(f"    Snapshot reads: {stats['snapshot']}")
    print(f"    Creates:        {stats['insert']}")
    print(f"    Updates:        {stats['update']}")
    print(f"    Deletes:        {stats['delete']}")
    print(f"    Skipped:        {stats['skipped']}")
    print(f"    Errors:         {stats['errors']}")
    return total


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--bootstrap', default='kafka:9094')
    parser.add_argument('--pg-host', default='postgres')
    parser.add_argument('--max-messages', type=int, default=50000)
    parser.add_argument('--timeout', type=int, default=20,
                        help='Seconds to wait if no messages')
    args = parser.parse_args()

    total = consume_loop(args.bootstrap, args.pg_host,
                         args.max_messages, args.timeout)
    sys.exit(0 if total >= 0 else 1)


if __name__ == '__main__':
    main()
