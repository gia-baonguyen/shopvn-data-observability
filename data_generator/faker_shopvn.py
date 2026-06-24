"""
============================================================
Data Generator cho ShopVN
============================================================
Mục đích: Sinh dữ liệu giả lập (synthetic data) cho e-commerce
         để demo project. Dùng Faker library.

Cách chạy:
    python faker_shopvn.py --users 1000 --orders-per-day 500 --days 30

Output: Insert thẳng vào PostgreSQL warehouse.raw schema.
============================================================
"""

import argparse
import random
from datetime import datetime, timedelta
from decimal import Decimal

import psycopg2
from faker import Faker
from psycopg2.extras import execute_batch

fake = Faker('vi_VN')  # Faker với locale Việt Nam
Faker.seed(42)
random.seed(42)

# ============================================================
# Constants — danh sách giá trị hợp lệ
# ============================================================

TIERS = ['bronze', 'silver', 'gold', 'platinum']
TIER_WEIGHTS = [0.5, 0.3, 0.15, 0.05]  # phần lớn là bronze

CATEGORIES = [
    'electronics', 'fashion', 'home', 'beauty',
    'sports', 'books', 'toys', 'grocery'
]

PAYMENT_METHODS = ['cod', 'momo', 'zalopay', 'credit_card', 'bank_transfer']

ORDER_STATUSES = ['pending', 'paid', 'shipped', 'delivered', 'cancelled']
STATUS_WEIGHTS = [0.05, 0.15, 0.20, 0.55, 0.05]  # phần lớn đã delivered

COUNTRIES = ['VN', 'TH', 'SG', 'MY', 'ID', 'PH']
COUNTRY_WEIGHTS = [0.85, 0.04, 0.04, 0.03, 0.02, 0.02]  # 85% VN


# ============================================================
# Database connection
# ============================================================

def get_connection(host='localhost', port=5432):
    """Kết nối PostgreSQL warehouse."""
    return psycopg2.connect(
        host=host,
        port=port,
        user='postgres',
        password='postgres',
        database='warehouse'
    )


# ============================================================
# Generators
# ============================================================

def generate_users(n: int) -> list:
    """Sinh n user."""
    users = []
    for user_id in range(1, n + 1):
        users.append((
            user_id,
            fake.email(),
            fake.name(),
            fake.phone_number()[:20],
            random.choices(COUNTRIES, weights=COUNTRY_WEIGHTS)[0],
            random.choices(TIERS, weights=TIER_WEIGHTS)[0],
            fake.date_time_between(start_date='-2y', end_date='-1d'),
        ))
    return users


def generate_products(n: int) -> list:
    """Sinh n product."""
    products = []
    for product_id in range(1, n + 1):
        category = random.choice(CATEGORIES)
        products.append((
            product_id,
            fake.catch_phrase()[:255],
            category,
            Decimal(random.randint(10000, 5000000)),  # 10k - 5tr VND
            random.randint(0, 1000),
            fake.date_time_between(start_date='-1y', end_date='-1d'),
        ))
    return products


def generate_orders(
    n_users: int,
    n_products: int,
    orders_per_day: int,
    days: int,
) -> list:
    """Sinh orders trong N ngày qua."""
    orders = []
    order_id = 1
    end_date = datetime.now()

    for day_offset in range(days, 0, -1):
        day_date = end_date - timedelta(days=day_offset)

        for _ in range(orders_per_day):
            user_id = random.randint(1, n_users)
            product_id = random.randint(1, n_products)
            quantity = random.randint(1, 5)
            # Amount = quantity * random price (mô phỏng)
            amount = Decimal(quantity * random.randint(10000, 1000000))
            status = random.choices(ORDER_STATUSES, weights=STATUS_WEIGHTS)[0]
            payment = random.choice(PAYMENT_METHODS)
            created_at = day_date + timedelta(
                hours=random.randint(0, 23),
                minutes=random.randint(0, 59)
            )

            orders.append((
                order_id, user_id, product_id, quantity,
                amount, status, payment, created_at
            ))
            order_id += 1

    return orders


# ============================================================
# Insert vào DB
# ============================================================

def insert_users(conn, users):
    sql = """
        INSERT INTO raw.raw_users
            (user_id, email, full_name, phone, country, tier, created_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (user_id) DO NOTHING
    """
    with conn.cursor() as cur:
        execute_batch(cur, sql, users, page_size=500)
    conn.commit()


def insert_products(conn, products):
    sql = """
        INSERT INTO raw.raw_products
            (product_id, name, category, price, stock, created_at)
        VALUES (%s, %s, %s, %s, %s, %s)
        ON CONFLICT (product_id) DO NOTHING
    """
    with conn.cursor() as cur:
        execute_batch(cur, sql, products, page_size=500)
    conn.commit()


def insert_orders(conn, orders):
    sql = """
        INSERT INTO raw.raw_orders
            (order_id, user_id, product_id, quantity, amount,
             status, payment_method, created_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (order_id) DO NOTHING
    """
    with conn.cursor() as cur:
        execute_batch(cur, sql, orders, page_size=1000)
    conn.commit()


# ============================================================
# Main
# ============================================================

def main():
    parser = argparse.ArgumentParser(description='ShopVN data generator')
    parser.add_argument('--users', type=int, default=1000)
    parser.add_argument('--products', type=int, default=200)
    parser.add_argument('--orders-per-day', type=int, default=500)
    parser.add_argument('--days', type=int, default=30)
    parser.add_argument('--host', default='localhost')
    parser.add_argument('--port', type=int, default=5432)
    args = parser.parse_args()

    print(f"[*] Connecting to PostgreSQL at {args.host}:{args.port}...")
    conn = get_connection(host=args.host, port=args.port)

    print(f"[*] Generating {args.users} users...")
    users = generate_users(args.users)
    insert_users(conn, users)
    print(f"    → {len(users)} users inserted")

    print(f"[*] Generating {args.products} products...")
    products = generate_products(args.products)
    insert_products(conn, products)
    print(f"    → {len(products)} products inserted")

    print(f"[*] Generating orders ({args.orders_per_day}/day × {args.days} days)...")
    orders = generate_orders(
        args.users, args.products, args.orders_per_day, args.days
    )
    insert_orders(conn, orders)
    print(f"    → {len(orders)} orders inserted")

    conn.close()
    print("[✓] Done!")


if __name__ == '__main__':
    main()
