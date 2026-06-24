"""
============================================================
Daily Increment Generator
============================================================
Mục đích: Mô phỏng dữ liệu mới phát sinh trong ngày hôm nay.
Được gọi bởi Airflow DAG mỗi đêm.

Khác với faker_shopvn.py (sinh data lịch sử lần đầu),
script này chỉ sinh CHO NGÀY HÔM QUA.
============================================================
"""

import argparse
import random
from datetime import datetime, timedelta
from decimal import Decimal

import psycopg2
from faker import Faker
from psycopg2.extras import execute_batch

fake = Faker('vi_VN')

ORDER_STATUSES = ['pending', 'paid', 'shipped', 'delivered', 'cancelled']
STATUS_WEIGHTS = [0.05, 0.15, 0.20, 0.55, 0.05]
PAYMENT_METHODS = ['cod', 'momo', 'zalopay', 'credit_card', 'bank_transfer']


def get_connection(host='postgres', port=5432):
    return psycopg2.connect(
        host=host, port=port,
        user='postgres', password='postgres', database='warehouse'
    )


def get_max_ids(conn):
    """Lấy ID tiếp theo cho user/product/order."""
    with conn.cursor() as cur:
        cur.execute("SELECT COALESCE(MAX(user_id), 0) FROM raw.raw_users")
        max_user = cur.fetchone()[0]
        cur.execute("SELECT COALESCE(MAX(product_id), 0) FROM raw.raw_products")
        max_product = cur.fetchone()[0]
        cur.execute("SELECT COALESCE(MAX(order_id), 0) FROM raw.raw_orders")
        max_order = cur.fetchone()[0]
    return max_user, max_product, max_order


def generate_daily_orders(
    target_date: datetime,
    count: int,
    max_user: int,
    max_product: int,
    start_order_id: int,
) -> list:
    """Sinh đơn hàng cho 1 ngày cụ thể."""
    orders = []
    for i in range(count):
        order_id = start_order_id + i
        user_id = random.randint(1, max_user) if max_user > 0 else 1
        product_id = random.randint(1, max_product) if max_product > 0 else 1
        quantity = random.randint(1, 5)
        amount = Decimal(quantity * random.randint(10000, 1000000))
        status = random.choices(ORDER_STATUSES, weights=STATUS_WEIGHTS)[0]
        payment = random.choice(PAYMENT_METHODS)
        created_at = target_date.replace(
            hour=random.randint(0, 23),
            minute=random.randint(0, 59),
            second=random.randint(0, 59),
        )
        orders.append((
            order_id, user_id, product_id, quantity,
            amount, status, payment, created_at
        ))
    return orders


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--date', help='YYYY-MM-DD (default: yesterday)')
    parser.add_argument('--count', type=int, default=500)
    parser.add_argument('--host', default='postgres')
    args = parser.parse_args()

    if args.date:
        target_date = datetime.strptime(args.date, '%Y-%m-%d')
    else:
        target_date = datetime.now() - timedelta(days=1)
    target_date = target_date.replace(hour=0, minute=0, second=0, microsecond=0)

    print(f"[*] Generating {args.count} orders for {target_date.date()}")

    conn = get_connection(host=args.host)
    max_user, max_product, max_order = get_max_ids(conn)

    if max_user == 0 or max_product == 0:
        print("[!] ERROR: No users/products. Run faker_shopvn.py first.")
        return

    orders = generate_daily_orders(
        target_date, args.count,
        max_user, max_product, max_order + 1
    )

    sql = """
        INSERT INTO raw.raw_orders
            (order_id, user_id, product_id, quantity, amount,
             status, payment_method, created_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (order_id) DO NOTHING
    """
    with conn.cursor() as cur:
        execute_batch(cur, sql, orders, page_size=500)
    conn.commit()
    conn.close()

    print(f"[✓] Inserted {len(orders)} orders for {target_date.date()}")


if __name__ == '__main__':
    main()
