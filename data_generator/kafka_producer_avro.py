"""
============================================================
Kafka Producer V2 — Avro + Schema Registry (Level 4 shift-left)
============================================================
Khác producer V1 (JSON):
- Dùng confluent-kafka.AvroSerializer
- Schema Registry validate MỖI event TRƯỚC khi vào Kafka
- Bad event (event_type không hợp lệ, missing field) → producer raise
  exception → KHÔNG vào Kafka

Cách chạy:
    python kafka_producer_avro.py --count 1000
    python kafka_producer_avro.py --bad-mode    # demo schema rejection
============================================================
"""

import argparse
import json
import random
import time
import uuid
from datetime import datetime

from confluent_kafka import Producer
from confluent_kafka.schema_registry import SchemaRegistryClient
from confluent_kafka.schema_registry.avro import AvroSerializer
from confluent_kafka.serialization import SerializationContext, MessageField, StringSerializer
from faker import Faker

fake = Faker('vi_VN')
random.seed(42)

# ============================================================
# Constants
# ============================================================

TOPIC = 'shopvn.events'
SCHEMA_SUBJECT = f'{TOPIC}-value'

EVENT_TYPES = [
    'page_view', 'product_view', 'add_to_cart',
    'remove_from_cart', 'checkout_start', 'purchase',
    'search', 'login', 'logout', 'signup'
]
EVENT_WEIGHTS = [0.35, 0.20, 0.10, 0.05, 0.08, 0.07, 0.08, 0.04, 0.02, 0.01]
PAGES = ['/', '/products', '/cart', '/checkout', '/category/electronics', '/search', '/account']
USER_AGENTS = [
    'Mozilla/5.0 (iPhone; CPU iPhone OS 16_0)',
    'Mozilla/5.0 (Linux; Android 13)',
    'Mozilla/5.0 (Windows NT 10.0; Win64)',
]


def fetch_schema_str(registry_url: str) -> str:
    """Fetch schema từ Schema Registry — đảm bảo producer dùng schema mới nhất."""
    client = SchemaRegistryClient({'url': registry_url})
    latest = client.get_latest_version(SCHEMA_SUBJECT)
    return latest.schema.schema_str


# ============================================================
# Event generator
# ============================================================

def generate_event(max_user_id=1000, max_product_id=200) -> dict:
    event_type = random.choices(EVENT_TYPES, weights=EVENT_WEIGHTS)[0]
    page_url = random.choice(PAGES)
    product_id = random.randint(1, max_product_id) if 'product' in event_type else None

    return {
        'event_id': str(uuid.uuid4()),
        'event_type': event_type,
        'user_id': random.randint(1, max_user_id),
        'session_id': str(uuid.uuid4()),
        'page_url': page_url,
        'product_id': product_id,
        'properties': _generate_properties(event_type),
        'user_agent': random.choice(USER_AGENTS),
        'ip_address': fake.ipv4(),
        'event_time': datetime.utcnow().isoformat(),
    }


def generate_bad_event() -> dict:
    """Sinh event với event_type không nằm trong Avro enum.
    Schema Registry sẽ REJECT khi producer cố serialize.
    """
    return {
        'event_id': str(uuid.uuid4()),
        'event_type': 'mysterious_unknown_type',   # ← Avro enum reject
        'user_id': 12345,
        'session_id': str(uuid.uuid4()),
        'page_url': '/hack',
        'product_id': None,
        'properties': {'evil': 'true'},
        'user_agent': 'BadBot/1.0',
        'ip_address': '1.2.3.4',
        'event_time': datetime.utcnow().isoformat(),
    }


def _generate_properties(event_type: str) -> dict:
    """Avro map<string,string> — properties phải toàn string."""
    if event_type == 'add_to_cart':
        return {'quantity': str(random.randint(1, 5)), 'price': str(random.randint(10000, 500000))}
    if event_type == 'purchase':
        return {'order_value': str(random.randint(50000, 5000000))}
    if event_type == 'search':
        return {'query': fake.word(), 'results_count': str(random.randint(0, 100))}
    return None


# ============================================================
# Delivery callback
# ============================================================

stats = {'delivered': 0, 'failed': 0, 'errors': {}}


def delivery_report(err, msg):
    if err is not None:
        stats['failed'] += 1
        reason = str(err)
        stats['errors'][reason[:80]] = stats['errors'].get(reason[:80], 0) + 1
    else:
        stats['delivered'] += 1


# ============================================================
# Main produce loop
# ============================================================

def produce_events(producer, avro_serializer, key_serializer, count, bad_mode=False):
    fn = generate_bad_event if bad_mode else generate_event
    for i in range(count):
        event = fn()
        try:
            producer.produce(
                topic=TOPIC,
                key=key_serializer(
                    str(event['user_id']),
                    SerializationContext(TOPIC, MessageField.KEY)
                ),
                value=avro_serializer(
                    event,
                    SerializationContext(TOPIC, MessageField.VALUE)
                ),
                on_delivery=delivery_report,
            )
        except Exception as e:
            # Avro serialization fail — KHÔNG gửi tới Kafka
            stats['failed'] += 1
            reason = type(e).__name__ + ': ' + str(e)[:100]
            stats['errors'][reason] = stats['errors'].get(reason, 0) + 1
            print(f"  ✗ Event {i+1} REJECTED by Schema Registry: {reason[:80]}")

        if (i + 1) % 100 == 0:
            producer.poll(0)
            print(f"  Produced {i+1}/{count} (delivered: {stats['delivered']}, failed: {stats['failed']})")

    producer.flush()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--bootstrap', default='kafka:9094')
    parser.add_argument('--schema-registry', default='http://schema-registry:8081')
    parser.add_argument('--count', type=int, default=1000)
    parser.add_argument('--bad-mode', action='store_true',
                        help='Sinh events có event_type INVALID — để demo Schema Registry reject')
    args = parser.parse_args()

    print(f"[*] Fetching schema from {args.schema_registry}...")
    schema_str = fetch_schema_str(args.schema_registry)

    schema_registry_client = SchemaRegistryClient({'url': args.schema_registry})
    avro_serializer = AvroSerializer(schema_registry_client, schema_str)
    key_serializer = StringSerializer('utf_8')

    producer = Producer({
        'bootstrap.servers': args.bootstrap,
        'acks': 'all',
    })

    mode = 'BAD events (demo reject)' if args.bad_mode else 'good events'
    print(f"[*] Producing {args.count} {mode} to topic '{TOPIC}'...")
    produce_events(producer, avro_serializer, key_serializer, args.count, args.bad_mode)

    print(f"\n[✓] Done.")
    print(f"    Delivered: {stats['delivered']}")
    print(f"    Failed:    {stats['failed']}")
    if stats['errors']:
        print(f"    Errors:")
        for err, cnt in stats['errors'].items():
            print(f"      [{cnt}x] {err}")


if __name__ == '__main__':
    main()
