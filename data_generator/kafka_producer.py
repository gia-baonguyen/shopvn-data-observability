"""
============================================================
Kafka Producer — Sinh clickstream events giả lập
============================================================
Mô phỏng app/web đẩy events vào Kafka topic `shopvn.events`.
Mỗi event là 1 JSON message.

Cách chạy:
    python kafka_producer.py --count 1000 --bootstrap kafka:9092

Hoặc chạy continuous mode:
    python kafka_producer.py --continuous --rate 10
============================================================
"""

import argparse
import json
import random
import time
import uuid
from datetime import datetime

from faker import Faker
from kafka import KafkaProducer

fake = Faker('vi_VN')
random.seed(42)

# ============================================================
# Constants
# ============================================================

EVENT_TYPES = [
    'page_view', 'product_view', 'add_to_cart',
    'remove_from_cart', 'checkout_start', 'purchase',
    'search', 'login', 'logout', 'signup'
]
EVENT_WEIGHTS = [0.35, 0.20, 0.10, 0.05, 0.08, 0.07, 0.08, 0.04, 0.02, 0.01]

PAGES = [
    '/', '/products', '/cart', '/checkout',
    '/category/electronics', '/category/fashion',
    '/product/{}', '/search', '/account'
]

USER_AGENTS = [
    'Mozilla/5.0 (iPhone; CPU iPhone OS 16_0)',
    'Mozilla/5.0 (Linux; Android 13)',
    'Mozilla/5.0 (Windows NT 10.0; Win64)',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X)',
]

TOPIC = 'shopvn.events'


# ============================================================
# Generate event
# ============================================================

def generate_event(max_user_id: int = 1000, max_product_id: int = 200) -> dict:
    """Sinh 1 event ngẫu nhiên."""
    event_type = random.choices(EVENT_TYPES, weights=EVENT_WEIGHTS)[0]

    page_url = random.choice(PAGES)
    product_id = random.randint(1, max_product_id) if 'product' in event_type or page_url == '/product/{}' else None
    if page_url == '/product/{}':
        page_url = f'/product/{product_id}'

    event = {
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
    return event


def _generate_properties(event_type: str) -> dict:
    """Tuỳ event type sinh properties khác nhau."""
    if event_type == 'add_to_cart':
        return {'quantity': random.randint(1, 5), 'price': random.randint(10000, 500000)}
    if event_type == 'purchase':
        return {'order_value': random.randint(50000, 5000000), 'items': random.randint(1, 10)}
    if event_type == 'search':
        return {'query': fake.word(), 'results_count': random.randint(0, 100)}
    return {}


# ============================================================
# Producer
# ============================================================

def create_producer(bootstrap_servers: str) -> KafkaProducer:
    return KafkaProducer(
        bootstrap_servers=bootstrap_servers,
        value_serializer=lambda v: json.dumps(v, default=str).encode('utf-8'),
        key_serializer=lambda k: k.encode('utf-8') if k else None,
        acks='all',          # đảm bảo broker xác nhận
        retries=3,
    )


def produce_batch(producer: KafkaProducer, count: int):
    """Sinh và gửi `count` events vào Kafka."""
    for i in range(count):
        event = generate_event()
        # Dùng user_id làm key để cùng 1 user vào cùng partition (giữ order)
        producer.send(TOPIC, key=str(event['user_id']), value=event)
        if (i + 1) % 100 == 0:
            print(f"  Sent {i + 1}/{count}")
    producer.flush()
    print(f"[✓] Done. Sent {count} events to topic '{TOPIC}'.")


def produce_continuous(producer: KafkaProducer, rate: float):
    """Stream events liên tục, ~`rate` events/giây."""
    interval = 1.0 / rate
    sent = 0
    print(f"[*] Streaming at {rate} events/s. Ctrl+C to stop.")
    try:
        while True:
            event = generate_event()
            producer.send(TOPIC, key=str(event['user_id']), value=event)
            sent += 1
            if sent % 50 == 0:
                producer.flush()
                print(f"  Sent: {sent}")
            time.sleep(interval)
    except KeyboardInterrupt:
        producer.flush()
        print(f"\n[✓] Stopped. Total sent: {sent}")


# ============================================================
# Main
# ============================================================

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--bootstrap', default='kafka:9094',
                        help='Kafka bootstrap (default: kafka:9094 in docker network)')
    parser.add_argument('--count', type=int, default=1000)
    parser.add_argument('--continuous', action='store_true',
                        help='Stream continuously (Ctrl+C to stop)')
    parser.add_argument('--rate', type=float, default=10.0,
                        help='Events/second for continuous mode')
    args = parser.parse_args()

    print(f"[*] Connecting to Kafka at {args.bootstrap}...")
    producer = create_producer(args.bootstrap)

    if args.continuous:
        produce_continuous(producer, args.rate)
    else:
        print(f"[*] Sending {args.count} events to '{TOPIC}'...")
        produce_batch(producer, args.count)

    producer.close()


if __name__ == '__main__':
    main()
