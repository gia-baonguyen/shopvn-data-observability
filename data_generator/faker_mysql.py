"""
============================================================
Faker MySQL Producer — Mô phỏng app backend INSERT vào OLTP
============================================================
Khác với faker_shopvn.py (INSERT thẳng vào warehouse Postgres),
script này:
  1. Validate ở app-side (Layer B của defense-in-depth)
  2. INSERT vào MySQL (Layer A — DB constraints sẽ catch)
  3. Lỗi → log vào oltp_dlq (Dead Letter Queue)
  4. Debezium tự CDC sang warehouse — KHÔNG cần script này biết

Cách chạy:
    python faker_mysql.py --users 1000 --products 200 --orders 5000
    python faker_mysql.py --inject-bad   # demo constraint reject
============================================================
"""

import argparse
import json
import random
import sys
from datetime import datetime, timedelta
from decimal import Decimal

import pymysql
from faker import Faker
from pymysql.err import IntegrityError, DataError

fake = Faker('vi_VN')
Faker.seed(42)
random.seed(42)

# ============================================================
# Valid values (must match MySQL CHECK constraints)
# ============================================================

VALID_TIERS = ('bronze', 'silver', 'gold', 'platinum')
VALID_COUNTRIES = ('VN', 'TH', 'SG', 'MY', 'ID', 'PH')
VALID_STATUSES = ('pending', 'paid', 'shipped', 'delivered', 'cancelled')
VALID_PAYMENTS = ('cod', 'momo', 'zalopay', 'credit_card', 'bank_transfer')

TIER_WEIGHTS = [0.5, 0.3, 0.15, 0.05]
COUNTRY_WEIGHTS = [0.85, 0.04, 0.04, 0.03, 0.02, 0.02]
STATUS_WEIGHTS = [0.05, 0.15, 0.20, 0.55, 0.05]


# ============================================================
# Connection
# ============================================================

def get_connection(host='mysql', port=3306):
    return pymysql.connect(
        host=host, port=port,
        user='app', password='app',
        database='shopvn_app',
        autocommit=False,
        charset='utf8mb4',
    )


# ============================================================
# Validators — Layer B (app-side)
# ============================================================

def validate_user(u: dict) -> tuple[bool, str]:
    if '@' not in u.get('email', '') or '.' not in u['email']:
        return False, 'invalid_email_format'
    if u.get('tier') not in VALID_TIERS:
        return False, f"invalid_tier:{u.get('tier')}"
    if u.get('country') not in VALID_COUNTRIES:
        return False, f"invalid_country:{u.get('country')}"
    return True, 'ok'


def validate_product(p: dict) -> tuple[bool, str]:
    if not p.get('name'):
        return False, 'empty_name'
    if p.get('price', 0) <= 0:
        return False, f"price_not_positive:{p.get('price')}"
    if p.get('stock', 0) < 0:
        return False, f"negative_stock:{p.get('stock')}"
    return True, 'ok'


def validate_order(o: dict) -> tuple[bool, str]:
    if o.get('quantity', 0) <= 0:
        return False, f"quantity_not_positive:{o.get('quantity')}"
    if o.get('amount', 0) <= 0:
        return False, f"amount_not_positive:{o.get('amount')}"
    if o.get('status') not in VALID_STATUSES:
        return False, f"invalid_status:{o.get('status')}"
    if o.get('payment_method') not in VALID_PAYMENTS:
        return False, f"invalid_payment:{o.get('payment_method')}"
    return True, 'ok'


# ============================================================
# Generators
# ============================================================

def generate_user() -> dict:
    return {
        'email': fake.unique.email(),
        'full_name': fake.name(),
        'phone': fake.phone_number()[:15],
        'country': random.choices(VALID_COUNTRIES, weights=COUNTRY_WEIGHTS)[0],
        'tier': random.choices(VALID_TIERS, weights=TIER_WEIGHTS)[0],
    }


def generate_product() -> dict:
    return {
        'name': fake.catch_phrase()[:255],
        'category': random.choice(['electronics', 'fashion', 'home',
                                   'beauty', 'sports', 'books']),
        'price': Decimal(random.randint(10000, 5000000)),
        'stock': random.randint(0, 1000),
    }


def generate_order(max_user_id: int, max_product_id: int) -> dict:
    qty = random.randint(1, 5)
    return {
        'user_id': random.randint(1, max_user_id),
        'product_id': random.randint(1, max_product_id),
        'quantity': qty,
        'amount': Decimal(qty * random.randint(10000, 1000000)),
        'status': random.choices(VALID_STATUSES, weights=STATUS_WEIGHTS)[0],
        'payment_method': random.choice(VALID_PAYMENTS),
    }


def generate_bad_order(max_user_id: int, max_product_id: int) -> dict:
    """Sinh order vi phạm constraint — để demo validation."""
    return random.choice([
        # Negative amount → CHECK chk_orders_amount fail
        {'user_id': random.randint(1, max_user_id),
         'product_id': random.randint(1, max_product_id),
         'quantity': 1, 'amount': Decimal(-1500),
         'status': 'paid', 'payment_method': 'momo'},
        # Invalid status → CHECK chk_orders_status fail
        {'user_id': random.randint(1, max_user_id),
         'product_id': random.randint(1, max_product_id),
         'quantity': 2, 'amount': Decimal(100000),
         'status': 'mysterious_status', 'payment_method': 'momo'},
        # user_id không tồn tại → FK fail
        {'user_id': 999999,
         'product_id': random.randint(1, max_product_id),
         'quantity': 1, 'amount': Decimal(50000),
         'status': 'paid', 'payment_method': 'cod'},
        # quantity = 0 → CHECK chk_orders_quantity fail
        {'user_id': random.randint(1, max_user_id),
         'product_id': random.randint(1, max_product_id),
         'quantity': 0, 'amount': Decimal(50000),
         'status': 'pending', 'payment_method': 'cod'},
    ])


# ============================================================
# Insert + DLQ
# ============================================================

stats = {'inserted': 0, 'app_rejected': 0, 'db_rejected': 0, 'reasons': {}}


def log_to_dlq(conn, table: str, payload: dict, reason: str):
    """Ghi vào oltp_dlq để audit."""
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO oltp_dlq (table_name, payload, error_reason) VALUES (%s, %s, %s)",
                (table, json.dumps(payload, default=str), reason[:500])
            )
            conn.commit()
    except Exception as e:
        print(f"[!] Failed to write DLQ: {e}")
        conn.rollback()
    stats['reasons'][reason[:60]] = stats['reasons'].get(reason[:60], 0) + 1


def safe_insert(conn, table: str, row: dict, validator):
    """3-layer insert: app validation → DB INSERT → catch DB constraint."""
    # Layer B: App validation
    is_valid, reason = validator(row)
    if not is_valid:
        stats['app_rejected'] += 1
        log_to_dlq(conn, table, row, f"APP: {reason}")
        return False

    # Layer A: DB constraint
    cols = ', '.join(row.keys())
    placeholders = ', '.join(['%s'] * len(row))
    sql = f"INSERT INTO {table} ({cols}) VALUES ({placeholders})"
    try:
        with conn.cursor() as cur:
            cur.execute(sql, list(row.values()))
        conn.commit()
        stats['inserted'] += 1
        return True
    except (IntegrityError, DataError) as e:
        conn.rollback()
        stats['db_rejected'] += 1
        log_to_dlq(conn, table, row, f"DB: {str(e)[:200]}")
        return False
    except Exception as e:
        conn.rollback()
        stats['db_rejected'] += 1
        log_to_dlq(conn, table, row, f"OTHER: {str(e)[:200]}")
        return False


# ============================================================
# Main
# ============================================================

def seed_users(conn, n: int):
    print(f"[*] Inserting {n} users into MySQL...")
    for i in range(n):
        safe_insert(conn, 'users', generate_user(), validate_user)
        if (i + 1) % 100 == 0:
            print(f"  Processed {i + 1}/{n}")


def seed_products(conn, n: int):
    print(f"[*] Inserting {n} products...")
    for i in range(n):
        safe_insert(conn, 'products', generate_product(), validate_product)
        if (i + 1) % 50 == 0:
            print(f"  Processed {i + 1}/{n}")


def seed_orders(conn, n: int, max_user_id: int, max_product_id: int,
                inject_bad: bool = False):
    print(f"[*] Inserting {n} orders (inject_bad={inject_bad})...")
    for i in range(n):
        if inject_bad and random.random() < 0.05:
            row = generate_bad_order(max_user_id, max_product_id)
        else:
            row = generate_order(max_user_id, max_product_id)
        safe_insert(conn, 'orders', row, validate_order)
        if (i + 1) % 500 == 0:
            print(f"  Processed {i + 1}/{n}")


def get_max_ids(conn):
    with conn.cursor() as cur:
        cur.execute("SELECT COALESCE(MAX(user_id), 0) FROM users")
        max_u = cur.fetchone()[0]
        cur.execute("SELECT COALESCE(MAX(product_id), 0) FROM products")
        max_p = cur.fetchone()[0]
    return max_u, max_p


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--host', default='mysql')
    parser.add_argument('--users', type=int, default=0,
                        help='Số users mới (0 = skip, dùng existing)')
    parser.add_argument('--products', type=int, default=0)
    parser.add_argument('--orders', type=int, default=500,
                        help='Số orders mới')
    parser.add_argument('--inject-bad', action='store_true',
                        help='Inject ~5%% bad orders để demo validation')
    args = parser.parse_args()

    print(f"[*] Connecting to MySQL at {args.host}:3306...")
    conn = get_connection(host=args.host)

    if args.users > 0:
        seed_users(conn, args.users)
    if args.products > 0:
        seed_products(conn, args.products)

    max_u, max_p = get_max_ids(conn)
    if max_u == 0 or max_p == 0:
        print("[!] No users/products. Add --users and --products on first run.")
        sys.exit(1)

    if args.orders > 0:
        seed_orders(conn, args.orders, max_u, max_p, args.inject_bad)

    conn.close()

    print(f"\n[✓] Done.")
    print(f"    Inserted:      {stats['inserted']}")
    print(f"    App rejected:  {stats['app_rejected']} (Layer B — app validation)")
    print(f"    DB rejected:   {stats['db_rejected']} (Layer A — DB constraints)")
    if stats['reasons']:
        print(f"    Top rejection reasons:")
        for reason, cnt in sorted(stats['reasons'].items(),
                                   key=lambda x: -x[1])[:5]:
            print(f"      [{cnt}x] {reason}")


if __name__ == '__main__':
    main()
