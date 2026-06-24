"""
============================================================
Kafka Consumer V2 — Avro deserialization
============================================================
Consumer dùng AvroDeserializer fetch schema từ Schema Registry.

Khác V1 (JSON):
- Messages trong Kafka đã là Avro binary
- Consumer tự fetch schema theo message → deserialize thành dict
- KHÔNG cần re-validate (đã enforce ở producer time)

Cách chạy:
    python kafka_consumer_avro.py --max-messages 5000 --timeout 20
============================================================
"""

import argparse
import json
import sys
from typing import List

import psycopg2
from confluent_kafka import Consumer
from confluent_kafka.schema_registry import SchemaRegistryClient
from confluent_kafka.schema_registry.avro import AvroDeserializer
from confluent_kafka.serialization import SerializationContext, MessageField
from psycopg2.extras import execute_batch

TOPIC = 'shopvn.events'
CONSUMER_GROUP = 'shopvn-warehouse-consumer-avro'


def get_connection(host='postgres'):
    return psycopg2.connect(
        host=host, port=5432,
        user='postgres', password='postgres', database='warehouse'
    )


def insert_events(conn, events: List[dict]) -> int:
    if not events:
        return 0
    sql = """
        INSERT INTO raw.raw_events
            (event_id, event_type, user_id, session_id, page_url,
             product_id, properties, user_agent, ip_address, event_time)
        VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s, %s)
        ON CONFLICT (event_id) DO NOTHING
    """
    rows = [
        (
            e['event_id'], e['event_type'], e.get('user_id'),
            e.get('session_id'), e.get('page_url'), e.get('product_id'),
            json.dumps(e.get('properties') or {}),
            e.get('user_agent'), e.get('ip_address'), e.get('event_time'),
        )
        for e in events
    ]
    with conn.cursor() as cur:
        execute_batch(cur, sql, rows, page_size=500)
    conn.commit()
    return len(rows)


def consume_and_insert(bootstrap, registry_url, host, max_messages, timeout):
    print(f"[*] Connecting to Kafka {bootstrap}, Schema Registry {registry_url}...")

    schema_registry_client = SchemaRegistryClient({'url': registry_url})
    avro_deserializer = AvroDeserializer(schema_registry_client)

    consumer = Consumer({
        'bootstrap.servers': bootstrap,
        'group.id': CONSUMER_GROUP,
        'auto.offset.reset': 'earliest',
        'enable.auto.commit': False,
    })
    consumer.subscribe([TOPIC])

    conn = get_connection(host=host)
    batch = []
    total = 0
    last_msg_time = None

    import time
    start = time.time()
    try:
        while True:
            msg = consumer.poll(timeout=2.0)
            if msg is None:
                if time.time() - start > timeout:
                    print(f"[*] No messages for {timeout}s. Stopping.")
                    break
                continue
            if msg.error():
                print(f"[!] Consumer error: {msg.error()}")
                continue

            start = time.time()   # reset idle timer

            try:
                event = avro_deserializer(
                    msg.value(),
                    SerializationContext(msg.topic(), MessageField.VALUE)
                )
            except Exception as e:
                print(f"[!] Avro deserialize fail: {e}")
                continue

            batch.append(event)
            if len(batch) >= 500:
                inserted = insert_events(conn, batch)
                total += inserted
                consumer.commit()
                print(f"  Batch insert: {inserted} (total: {total})")
                batch = []

            if total >= max_messages:
                break
    finally:
        if batch:
            inserted = insert_events(conn, batch)
            total += inserted
            consumer.commit()
            print(f"  Final batch: {inserted}")
        consumer.close()
        conn.close()

    print(f"[✓] Total events inserted: {total}")
    return total


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--bootstrap', default='kafka:9094')
    parser.add_argument('--schema-registry', default='http://schema-registry:8081')
    parser.add_argument('--host', default='postgres')
    parser.add_argument('--max-messages', type=int, default=10000)
    parser.add_argument('--timeout', type=int, default=15)
    args = parser.parse_args()

    total = consume_and_insert(args.bootstrap, args.schema_registry,
                               args.host, args.max_messages, args.timeout)
    sys.exit(0)


if __name__ == '__main__':
    main()
