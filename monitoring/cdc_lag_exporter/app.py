"""
============================================================
CDC Lag Exporter — expose Prometheus metrics về CDC replication
============================================================
Metrics expose:
  cdc_lag_rows{source="..."}        — số rows MySQL có nhiều hơn warehouse
  cdc_freshness_seconds{source}     — số giây từ lần ingest cuối ở warehouse
  cdc_source_count{source}          — total rows ở source (MySQL)
  cdc_target_count{source}          — total rows ở target (PostgreSQL)
  cdc_exporter_up                   — health
  cdc_exporter_error_total{kind}    — errors

Scrape: Prometheus đi GET /metrics mỗi 15s.
============================================================
"""

import os
import time
from datetime import datetime, timezone

import pymysql
import psycopg2
from fastapi import FastAPI, Response
from kafka import KafkaConsumer, TopicPartition

app = FastAPI()

KAFKA_BOOTSTRAP = os.getenv('KAFKA_BOOTSTRAP', 'kafka:9094')
CDC_CONSUMER_GROUP = 'shopvn-cdc-warehouse'

# Map từ table → CDC topic
CDC_TOPICS = {
    'orders': 'shopvn.shopvn_app.orders',
    'users': 'shopvn.shopvn_app.users',
    'products': 'shopvn.shopvn_app.products',
}


def get_kafka_consumer_lag(group_id: str, topic: str):
    """Lag = end_offset - committed_offset (chuẩn Kafka consumer lag)."""
    try:
        c = KafkaConsumer(
            bootstrap_servers=KAFKA_BOOTSTRAP,
            group_id=group_id,
            enable_auto_commit=False,
            consumer_timeout_ms=3000,
        )
        partitions = c.partitions_for_topic(topic)
        if not partitions:
            c.close()
            return 0
        tps = [TopicPartition(topic, p) for p in partitions]
        end_offsets = c.end_offsets(tps)
        total_lag = 0
        for tp in tps:
            committed = c.committed(tp) or 0
            end = end_offsets.get(tp, 0)
            total_lag += max(0, end - committed)
        c.close()
        return total_lag
    except Exception:
        errors['kafka_admin'] = errors.get('kafka_admin', 0) + 1
        return -1

MYSQL_HOST = os.getenv('MYSQL_HOST', 'mysql')
MYSQL_USER = os.getenv('MYSQL_USER', 'app')
MYSQL_PASSWORD = os.getenv('MYSQL_PASSWORD', 'app')
MYSQL_DATABASE = os.getenv('MYSQL_DATABASE', 'shopvn_app')

PG_HOST = os.getenv('PG_HOST', 'postgres')
PG_USER = os.getenv('PG_USER', 'postgres')
PG_PASSWORD = os.getenv('PG_PASSWORD', 'postgres')
PG_DATABASE = os.getenv('PG_DATABASE', 'warehouse')

# Map MySQL table → (warehouse table, primary key column)
TABLE_MAP = {
    'orders': ('raw.raw_orders', 'order_id'),
    'users': ('raw.raw_users', 'user_id'),
    'products': ('raw.raw_products', 'product_id'),
}

errors = {'mysql_conn': 0, 'pg_conn': 0, 'query': 0, 'kafka_admin': 0}


def get_mysql_conn():
    return pymysql.connect(
        host=MYSQL_HOST, user=MYSQL_USER, password=MYSQL_PASSWORD,
        database=MYSQL_DATABASE, connect_timeout=5
    )


def get_pg_conn():
    return psycopg2.connect(
        host=PG_HOST, user=PG_USER, password=PG_PASSWORD,
        database=PG_DATABASE, connect_timeout=5
    )


def collect_metrics():
    metrics = {
        'kafka_lag': {},          # ← MỚI: Kafka consumer lag (true CDC lag)
        'lag_rows': {},
        'freshness_seconds': {},
        'source_count': {},
        'target_count': {},
    }

    # Kafka consumer lag — chuẩn industry, không bị nhiễu bởi batch data
    for table, topic in CDC_TOPICS.items():
        metrics['kafka_lag'][table] = get_kafka_consumer_lag(CDC_CONSUMER_GROUP, topic)

    # MySQL: count + lấy danh sách PKs (để check tồn tại ở PG)
    # Optimize: chỉ check PKs ở MySQL có ID > MIN(pg_pk) — bỏ qua range thấp
    mysql_data = {}
    try:
        m = get_mysql_conn()
        with m.cursor() as cur:
            for mysql_tbl, (pg_tbl, pk) in TABLE_MAP.items():
                cur.execute(f"SELECT COUNT(*), COALESCE(MAX({pk}), 0) FROM {mysql_tbl}")
                cnt, max_pk = cur.fetchone()
                mysql_data[mysql_tbl] = (cnt, max_pk)
        m.close()
    except Exception:
        errors['mysql_conn'] += 1

    # PostgreSQL: count + max PK + freshness
    pg_data = {}
    try:
        p = get_pg_conn()
        with p.cursor() as cur:
            for mysql_tbl, (pg_tbl, pk) in TABLE_MAP.items():
                cur.execute(f"""
                    SELECT COUNT(*),
                           COALESCE(MAX({pk}), 0),
                           EXTRACT(EPOCH FROM (NOW() - MAX(ingested_at)))
                    FROM {pg_tbl}
                """)
                cnt, max_pk, freshness = cur.fetchone()
                pg_data[mysql_tbl] = (cnt, max_pk, freshness or 0)
        p.close()
    except Exception:
        errors['pg_conn'] += 1

    # Compute lag: COUNT MySQL PKs KHÔNG tồn tại ở PG.
    # Đây là metric chính xác bất chấp PG có batch data với ID overlap.
    for mysql_tbl, (pg_tbl, pk) in TABLE_MAP.items():
        if mysql_tbl in mysql_data and mysql_tbl in pg_data:
            mysql_cnt, mysql_max = mysql_data[mysql_tbl]
            pg_cnt, pg_max, freshness = pg_data[mysql_tbl]

            # Count MySQL rows MISSING ở PG (= true CDC lag)
            try:
                m2 = get_mysql_conn()
                p2 = get_pg_conn()
                with m2.cursor() as cur:
                    cur.execute(f"SELECT {pk} FROM {mysql_tbl}")
                    mysql_pks = {r[0] for r in cur.fetchall()}
                with p2.cursor() as cur:
                    cur.execute(f"SELECT {pk} FROM {pg_tbl}")
                    pg_pks = {r[0] for r in cur.fetchall()}
                m2.close()
                p2.close()
                missing_in_pg = len(mysql_pks - pg_pks)
                metrics['lag_rows'][mysql_tbl] = missing_in_pg
            except Exception:
                errors['query'] += 1
                metrics['lag_rows'][mysql_tbl] = -1

            metrics['freshness_seconds'][mysql_tbl] = freshness
            metrics['source_count'][mysql_tbl] = mysql_cnt
            metrics['target_count'][mysql_tbl] = pg_cnt

    return metrics


def format_prometheus(metrics):
    lines = [
        "# HELP cdc_kafka_lag Kafka consumer lag (true CDC lag — offset based)",
        "# TYPE cdc_kafka_lag gauge",
    ]
    for src, val in metrics['kafka_lag'].items():
        lines.append(f'cdc_kafka_lag{{source="{src}"}} {val}')

    lines += [
        "# HELP cdc_lag_rows Rows MySQL OLTP has more than PostgreSQL warehouse",
        "# TYPE cdc_lag_rows gauge",
    ]
    for src, val in metrics['lag_rows'].items():
        lines.append(f'cdc_lag_rows{{source="{src}"}} {val}')

    lines += [
        "# HELP cdc_freshness_seconds Seconds since last ingestion into warehouse",
        "# TYPE cdc_freshness_seconds gauge",
    ]
    for src, val in metrics['freshness_seconds'].items():
        lines.append(f'cdc_freshness_seconds{{source="{src}"}} {val}')

    lines += [
        "# HELP cdc_source_count Total rows in source MySQL",
        "# TYPE cdc_source_count gauge",
    ]
    for src, val in metrics['source_count'].items():
        lines.append(f'cdc_source_count{{source="{src}"}} {val}')

    lines += [
        "# HELP cdc_target_count Total rows in target PostgreSQL warehouse",
        "# TYPE cdc_target_count gauge",
    ]
    for src, val in metrics['target_count'].items():
        lines.append(f'cdc_target_count{{source="{src}"}} {val}')

    lines += [
        "# HELP cdc_exporter_up 1 if exporter healthy",
        "# TYPE cdc_exporter_up gauge",
        f'cdc_exporter_up 1',
        "# HELP cdc_exporter_errors_total Cumulative errors",
        "# TYPE cdc_exporter_errors_total counter",
    ]
    for kind, val in errors.items():
        lines.append(f'cdc_exporter_errors_total{{kind="{kind}"}} {val}')

    return "\n".join(lines) + "\n"


@app.get("/metrics")
def metrics_endpoint():
    metrics = collect_metrics()
    text = format_prometheus(metrics)
    return Response(content=text, media_type="text/plain; version=0.0.4")


@app.get("/health")
def health():
    return {"status": "ok", "errors": errors}


@app.get("/")
def root():
    return {
        "service": "cdc_lag_exporter",
        "endpoints": ["/metrics", "/health"],
    }
