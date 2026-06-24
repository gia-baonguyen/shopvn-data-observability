"""
============================================================
CDC Lineage Emit Helper
============================================================
Map Kafka topic → (mysql source, postgres target).
Gọi từ data_generator/cdc_consumer_mysql.py mỗi khi flush batch.
============================================================
"""

import logging
from typing import List

from .client import emit_pair

log = logging.getLogger("lineage.cdc")

# Map Kafka topic → (mysql_namespace_name, mysql_table, postgres_namespace_name, raw_table)
TOPIC_MAP = {
    "shopvn.shopvn_app.users":    ("mysql", "shopvn_app.users",    "postgres", "warehouse.raw.raw_users"),
    "shopvn.shopvn_app.products": ("mysql", "shopvn_app.products", "postgres", "warehouse.raw.raw_products"),
    "shopvn.shopvn_app.orders":   ("mysql", "shopvn_app.orders",   "postgres", "warehouse.raw.raw_orders"),
}


def emit_cdc_flush(topic: str, rows_processed: int, batch_id: str = "") -> str:
    """Emit lineage event cho 1 CDC batch flush.

    Job: "cdc.flush_<table>" trong namespace "cdc"
    Input: mysql table
    Output: postgres raw table
    Stats facet: rows_processed
    """
    if topic not in TOPIC_MAP:
        log.warning("Unknown topic for lineage: %s", topic)
        return ""

    mysql_ns, mysql_table, pg_ns, pg_table = TOPIC_MAP[topic]
    table_short = mysql_table.split(".")[-1]
    try:
        run_id = emit_pair(
            job_namespace="cdc",
            job_name=f"cdc.flush_{table_short}",
            inputs=[{"namespace": mysql_ns, "name": mysql_table}],
            outputs=[{"namespace": pg_ns, "name": pg_table}],
            facets={
                "stats": {
                    "_producer": "shopvn-cdc-consumer",
                    "_schemaURL": "https://openlineage.io/spec/facets/1-0-0/StatsFacet.json",
                    "rowsProcessed": rows_processed,
                    "batchId": batch_id,
                },
            },
        )
        return run_id
    except Exception as e:
        log.warning("emit_cdc_flush failed: %s", e)
        return ""
