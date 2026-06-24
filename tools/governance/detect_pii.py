"""
============================================================
PII Detection Scanner — CLI
============================================================
Scan MySQL + Postgres → detect PII columns → output JSON report.

3 detector stages chạy parallel cho mỗi column:
  1. Column name heuristic (luôn chạy, không cần data)
  2. Semantic hint từ contract YAML (nếu có)
  3. Sample value regex (sample 100 rows từ DB)

Output: governance/pii_inventory.json
Usage:
  python -m tools.governance.detect_pii --scan mysql
  python -m tools.governance.detect_pii --scan postgres
  python -m tools.governance.detect_pii --scan all
  python -m tools.governance.detect_pii --output governance/pii_inventory.json
============================================================
"""

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Dict, List, Optional

import pymysql
import psycopg2

from .patterns import (
    PIIMatch,
    aggregate_matches,
    classify_by_column_name,
    classify_by_semantic,
    classify_by_value,
)


# ============================================================
# DB connection helpers
# ============================================================

def mysql_conn(host: str, user: str, password: str, db: str):
    return pymysql.connect(host=host, port=3306, user=user, password=password,
                           database=db, cursorclass=pymysql.cursors.DictCursor)


def postgres_conn(host: str, user: str, password: str, db: str):
    return psycopg2.connect(host=host, port=5432, user=user, password=password, database=db)


# ============================================================
# Schema introspection
# ============================================================

def list_mysql_columns(conn, database: str) -> List[Dict]:
    """Lấy mọi (table, column) trong database. Skip system tables."""
    with conn.cursor() as cur:
        cur.execute("""
            SELECT TABLE_NAME, COLUMN_NAME, DATA_TYPE, IS_NULLABLE, COLUMN_COMMENT
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_SCHEMA = %s
              AND TABLE_NAME NOT LIKE 'oltp_dlq%%'
            ORDER BY TABLE_NAME, ORDINAL_POSITION
        """, (database,))
        return cur.fetchall()


def list_postgres_columns(conn, schema: str = "raw") -> List[Dict]:
    """Lấy mọi (table, column) trong schema cho trước."""
    with conn.cursor() as cur:
        cur.execute("""
            SELECT table_name, column_name, data_type, is_nullable, ''  AS column_comment
            FROM information_schema.columns
            WHERE table_schema = %s
            ORDER BY table_name, ordinal_position
        """, (schema,))
        rows = cur.fetchall()
        return [
            {"TABLE_NAME": r[0], "COLUMN_NAME": r[1], "DATA_TYPE": r[2],
             "IS_NULLABLE": r[3], "COLUMN_COMMENT": r[4]}
            for r in rows
        ]


def sample_values_mysql(conn, table: str, column: str, n: int = 100) -> List:
    """Sample n giá trị non-null từ MySQL column."""
    try:
        with conn.cursor() as cur:
            cur.execute(
                f"SELECT `{column}` FROM `{table}` WHERE `{column}` IS NOT NULL LIMIT {n}"
            )
            return [str(r[column]) for r in cur.fetchall()]
    except Exception as e:
        print(f"  [WARN] Sample failed {table}.{column}: {e}", file=sys.stderr)
        return []


def sample_values_postgres(conn, schema: str, table: str, column: str, n: int = 100) -> List:
    try:
        with conn.cursor() as cur:
            cur.execute(
                f'SELECT "{column}" FROM "{schema}"."{table}" '
                f'WHERE "{column}" IS NOT NULL LIMIT {n}'
            )
            return [str(r[0]) for r in cur.fetchall()]
    except Exception as e:
        print(f"  [WARN] Sample failed {schema}.{table}.{column}: {e}", file=sys.stderr)
        return []


# ============================================================
# Contract-derived semantic hints
# ============================================================

def load_contract_hints(contracts_dir: Path) -> Dict[str, Dict[str, str]]:
    """Build map: {table_name: {column_name: semantic_text}}.

    Tìm semantic + description trong mọi field của mọi contract YAML.
    """
    import yaml

    hints = {}
    for yml in contracts_dir.glob("*.contract.yml"):
        try:
            data = yaml.safe_load(yml.read_text(encoding="utf-8"))
            table = data.get("producer", {}).get("table")
            if not table:
                continue
            table_hints = {}
            for field in data.get("schema", {}).get("fields", []):
                col = field.get("name")
                if not col:
                    continue
                text = " ".join(filter(None, [
                    field.get("semantic", ""),
                    field.get("description", ""),
                ]))
                if field.get("pii"):
                    text = "PII " + text
                if text.strip():
                    table_hints[col] = text
            hints[table] = table_hints
        except Exception as e:
            print(f"  [WARN] Failed to parse {yml}: {e}", file=sys.stderr)
    return hints


# ============================================================
# Main scan orchestration
# ============================================================

def scan_column(
    table: str,
    column: str,
    sample_values: List[str],
    semantic_hint: Optional[str],
) -> List[PIIMatch]:
    """Run all 3 detectors on 1 column → list of PIIMatch."""
    matches: List[PIIMatch] = []

    # Detector 1: column name
    for pattern_name, classif, conf in classify_by_column_name(column):
        matches.append(PIIMatch(
            column=column, table=table, classification=classif,
            detector="column_name", pattern_name=pattern_name, confidence=conf,
        ))

    # Detector 2: semantic from contract
    if semantic_hint:
        for hint, classif, conf in classify_by_semantic(semantic_hint):
            matches.append(PIIMatch(
                column=column, table=table, classification=classif,
                detector="semantic", pattern_name=hint, confidence=conf,
            ))

    # Detector 3: value regex on samples
    if sample_values:
        # Count match rate
        pattern_hits: Dict[str, List[tuple]] = {}  # pattern_name → [(classif, conf, value)]
        for v in sample_values:
            for pname, classif, conf in classify_by_value(v):
                pattern_hits.setdefault(pname, []).append((classif, conf, v))

        for pname, hits in pattern_hits.items():
            hit_rate = len(hits) / len(sample_values)
            if hit_rate >= 0.3:  # ≥30% rows match → flag column
                classif = hits[0][0]
                conf = hits[0][1] * hit_rate  # scale confidence theo hit rate
                matches.append(PIIMatch(
                    column=column, table=table, classification=classif,
                    detector="regex", pattern_name=pname, confidence=round(conf, 3),
                    sample_value=hits[0][2][:40],
                ))
    return matches


def scan_source(
    source: str,
    columns: List[Dict],
    sample_fn,
    contract_hints: Dict[str, Dict[str, str]],
) -> Dict:
    """Scan all columns in a source → produce per-table inventory dict."""
    inventory: Dict[str, Dict[str, dict]] = {}  # {table: {column: verdict}}
    for c in columns:
        table = c["TABLE_NAME"]
        column = c["COLUMN_NAME"]
        sem = contract_hints.get(table, {}).get(column)
        samples = sample_fn(table, column)

        matches = scan_column(table, column, samples, sem)
        verdict = aggregate_matches(matches)
        if verdict["classification"] not in ("public", "internal"):
            inventory.setdefault(table, {})[column] = {
                **verdict,
                "data_type": c["DATA_TYPE"],
                "matches": [asdict(m) for m in matches],
            }
    return inventory


def main():
    parser = argparse.ArgumentParser(description="ShopVN PII Detection Scanner")
    parser.add_argument("--scan", choices=["mysql", "postgres", "all"], default="all")
    parser.add_argument("--mysql-host", default="localhost")
    parser.add_argument("--mysql-user", default="app")
    parser.add_argument("--mysql-password", default="app")
    parser.add_argument("--mysql-db", default="shopvn_app")
    parser.add_argument("--postgres-host", default="localhost")
    parser.add_argument("--postgres-user", default="postgres")
    parser.add_argument("--postgres-password", default="postgres")
    parser.add_argument("--postgres-db", default="warehouse")
    parser.add_argument("--postgres-schema", default="raw")
    parser.add_argument(
        "--contracts-dir", default="contracts",
        help="Directory chứa contracts/*.yml (cho semantic hints)",
    )
    parser.add_argument(
        "--output", default="governance/pii_inventory.json",
        help="JSON output file",
    )
    parser.add_argument(
        "--sample-size", type=int, default=100,
        help="Sample N rows mỗi column cho regex check",
    )
    args = parser.parse_args()

    contracts_dir = Path(args.contracts_dir)
    contract_hints = load_contract_hints(contracts_dir) if contracts_dir.exists() else {}
    print(f"[*] Loaded semantic hints cho {len(contract_hints)} tables")

    report = {
        "scanner_version": "0.1.0",
        "sources": {},
        "summary": {},
    }

    # --- MySQL scan ---
    if args.scan in ("mysql", "all"):
        print(f"[*] Connecting MySQL {args.mysql_host}/{args.mysql_db}...")
        try:
            conn = mysql_conn(args.mysql_host, args.mysql_user, args.mysql_password, args.mysql_db)
            columns = list_mysql_columns(conn, args.mysql_db)
            print(f"    Found {len(columns)} columns across MySQL tables")
            inventory = scan_source(
                "mysql",
                columns,
                lambda t, c: sample_values_mysql(conn, t, c, args.sample_size),
                contract_hints,
            )
            report["sources"]["mysql"] = inventory
            conn.close()
        except Exception as e:
            print(f"    [ERROR] MySQL scan failed: {e}", file=sys.stderr)
            report["sources"]["mysql"] = {"_error": str(e)}

    # --- Postgres scan ---
    if args.scan in ("postgres", "all"):
        print(f"[*] Connecting Postgres {args.postgres_host}/{args.postgres_db}.{args.postgres_schema}...")
        try:
            conn = postgres_conn(args.postgres_host, args.postgres_user,
                                 args.postgres_password, args.postgres_db)
            columns = list_postgres_columns(conn, args.postgres_schema)
            print(f"    Found {len(columns)} columns in {args.postgres_schema}")
            inventory = scan_source(
                "postgres",
                columns,
                lambda t, c: sample_values_postgres(conn, args.postgres_schema, t, c, args.sample_size),
                contract_hints,
            )
            report["sources"]["postgres"] = inventory
            conn.close()
        except Exception as e:
            print(f"    [ERROR] Postgres scan failed: {e}", file=sys.stderr)
            report["sources"]["postgres"] = {"_error": str(e)}

    # --- Summary ---
    total_pii = 0
    by_level = {"confidential": 0, "restricted": 0}
    for src, inv in report["sources"].items():
        if isinstance(inv, dict) and "_error" not in inv:
            for tbl, cols in inv.items():
                for col, verdict in cols.items():
                    total_pii += 1
                    by_level[verdict["classification"]] = by_level.get(verdict["classification"], 0) + 1
    report["summary"] = {
        "total_pii_columns": total_pii,
        "by_classification": by_level,
    }

    # Write output
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n[OK] Inventory written to {out}")
    print(f"     Total PII columns: {total_pii}")
    for level, count in by_level.items():
        print(f"       {level}: {count}")


if __name__ == "__main__":
    main()
