"""
============================================================
Kafka Consumer — Đọc events từ Kafka và INSERT vào PostgreSQL
============================================================
Được Airflow gọi mỗi lần DAG chạy. Đọc tất cả messages mới
từ topic `shopvn.events` rồi batch INSERT vào raw.raw_events.

Cách chạy:
    python kafka_consumer.py --max-messages 5000 --timeout 30

Trong Airflow DAG: gọi qua subprocess.
============================================================
"""

import argparse
import json
import sys
from typing import List

import psycopg2
from kafka import KafkaConsumer, TopicPartition
from psycopg2.extras import execute_batch

TOPIC = 'shopvn.events'
CONSUMER_GROUP = 'shopvn-warehouse-consumer'


def get_connection(host='postgres'):
    return psycopg2.connect(
        host=host, port=5432,
        user='postgres', password='postgres', database='warehouse'
    )


def create_consumer(bootstrap_servers: str, timeout_ms: int):
    """Tạo consumer trong group `shopvn-warehouse-consumer`.

    Group này GIỮ offset — chạy lại sẽ tiếp tục từ điểm cuối.
    """
    return KafkaConsumer(
        TOPIC,
        bootstrap_servers=bootstrap_servers,
        group_id=CONSUMER_GROUP,
        auto_offset_reset='earliest',    # nếu group mới → đọc từ đầu
        enable_auto_commit=False,         # commit thủ công sau khi INSERT xong
        value_deserializer=lambda v: json.loads(v.decode('utf-8')),
        consumer_timeout_ms=timeout_ms,
    )


def insert_events(conn, events: List[dict]):
    """Batch INSERT events vào raw.raw_events."""
    if not events:
        return 0

    sql = """
        INSERT INTO raw.raw_events
            (event_id, event_type, user_id, session_id, page_url,
             product_id, properties, user_agent, ip_address, event_time)
        VALUES
            (%s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s, %s)
        ON CONFLICT (event_id) DO NOTHING
    """
    rows = [
        (
            e['event_id'], e['event_type'], e.get('user_id'),
            e.get('session_id'), e.get('page_url'), e.get('product_id'),
            json.dumps(e.get('properties', {})),
            e.get('user_agent'), e.get('ip_address'), e.get('event_time'),
        )
        for e in events
    ]
    with conn.cursor() as cur:
        execute_batch(cur, sql, rows, page_size=500)
    conn.commit()
    return len(rows)


def consume_and_insert(bootstrap: str, host: str, max_messages: int, timeout: int):
    print(f"[*] Connecting to Kafka {bootstrap} and PostgreSQL {host}...")
    consumer = create_consumer(bootstrap, timeout_ms=timeout * 1000)
    conn = get_connection(host=host)

    batch = []
    total = 0
    try:
        for msg in consumer:
            batch.append(msg.value)
            if len(batch) >= 500:
                inserted = insert_events(conn, batch)
                total += inserted
                consumer.commit()
                print(f"  Batch insert: {inserted} (total: {total})")
                batch = []
            if total >= max_messages:
                break
    except StopIteration:
        pass   # consumer timeout — no more messages

    # Flush remaining
    if batch:
        inserted = insert_events(conn, batch)
        total += inserted
        consumer.commit()
        print(f"  Final batch: {inserted}")

    conn.close()
    consumer.close()
    print(f"[✓] Total events inserted: {total}")
    return total


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--bootstrap', default='kafka:9094')
    parser.add_argument('--host', default='postgres', help='PostgreSQL host')
    parser.add_argument('--max-messages', type=int, default=10000)
    parser.add_argument('--timeout', type=int, default=15,
                        help='Seconds to wait if no messages')
    args = parser.parse_args()

    total = consume_and_insert(args.bootstrap, args.host, args.max_messages, args.timeout)
    sys.exit(0 if total >= 0 else 1)


if __name__ == '__main__':
    main()
