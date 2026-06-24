"""
============================================================
Contract Validator — CLI tool
============================================================
3 checks per contract:
  1. JSON Schema validation (YAML structure)
  2. Cross-check với MySQL OLTP — table/columns/types khớp
  3. Cross-check với Schema Registry — đã có Avro chưa (warn only)

Cách chạy:
    python -m tools.contracts.validate contracts/orders.contract.yml
    python -m tools.contracts.validate contracts/*.contract.yml
    python -m tools.contracts.validate --all
    python -m tools.contracts.validate --skip-mysql contracts/users.contract.yml

Exit code: 0 = all OK, 1 = có lỗi.
============================================================
"""

import argparse
import os
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import importlib
from .loader import (
    ContractError,
    ContractV1,
    Field,
    find_all_contracts,
    load_contract,
    load_json_schema,
    validate_against_json_schema,
)


# ============================================================
# Type compatibility — contract type → MySQL types
# ============================================================

CONTRACT_TO_MYSQL = {
    "int": {"int", "integer", "bigint", "smallint", "tinyint", "mediumint"},
    "bigint": {"bigint"},
    "smallint": {"smallint"},
    "tinyint": {"tinyint"},
    "decimal": {"decimal", "numeric"},
    "varchar": {"varchar", "char"},
    "text": {"text", "mediumtext", "longtext"},
    "timestamp": {"timestamp", "datetime"},
    "date": {"date"},
    "boolean": {"tinyint", "boolean", "bool"},
    "enum": {"varchar", "char"},     # ShopVN dùng VARCHAR + CHECK constraint
    "json": {"json", "longtext"},
}


def types_compatible(contract_type: str, mysql_type: str) -> bool:
    """Check 1 cột MySQL có compatible với contract type."""
    base = re.match(r"^(\w+)", contract_type)
    if not base:
        return False
    contract_base = base.group(1).lower()

    base_my = re.match(r"^(\w+)", mysql_type.lower())
    if not base_my:
        return False
    mysql_base = base_my.group(1)

    allowed = CONTRACT_TO_MYSQL.get(contract_base, set())
    return mysql_base in allowed


# ============================================================
# MySQL introspection
# ============================================================

def get_mysql_columns(
    host: str, port: int, user: str, password: str,
    database: str, table: str,
) -> Optional[List[Dict]]:
    """Query MySQL INFORMATION_SCHEMA. Trả về None nếu connect fail."""
    try:
        import pymysql
    except ImportError:
        return None

    try:
        conn = pymysql.connect(
            host=host, port=port, user=user, password=password,
            database=database, connect_timeout=5,
        )
        with conn.cursor() as cur:
            cur.execute(
                """SELECT column_name, data_type, is_nullable, column_key
                   FROM information_schema.columns
                   WHERE table_schema = %s AND table_name = %s
                   ORDER BY ordinal_position""",
                (database, table)
            )
            rows = cur.fetchall()
        conn.close()
        return [
            {"name": r[0], "type": r[1], "nullable": r[2] == "YES", "key": r[3]}
            for r in rows
        ]
    except Exception as e:
        return None


# ============================================================
# Checks
# ============================================================

def check_yaml_schema(contract: ContractV1) -> List[str]:
    """JSON Schema validation."""
    if not contract.raw_dict:
        return ["Contract raw_dict not loaded"]
    schema = load_json_schema()
    return validate_against_json_schema(contract.raw_dict, schema)


def check_mysql_alignment(contract: ContractV1, mysql_cfg: dict) -> List[str]:
    """Cross-check với MySQL OLTP."""
    errors = []
    if contract.producer.system != "mysql":
        return []  # skip non-mysql producers

    cols = get_mysql_columns(
        host=mysql_cfg.get("host", "localhost"),
        port=mysql_cfg.get("port", 3306),
        user=mysql_cfg.get("user", "app"),
        password=mysql_cfg.get("password", "app"),
        database=contract.producer.database,
        table=contract.producer.table,
    )

    if cols is None:
        errors.append(
            f"[MySQL] Không thể connect tới {mysql_cfg.get('host')}:"
            f"{mysql_cfg.get('port')} hoặc bảng `{contract.producer.database}."
            f"{contract.producer.table}` không tồn tại. (Skip với --skip-mysql nếu muốn)"
        )
        return errors

    actual_names = {c["name"] for c in cols}
    contract_names = set(contract.field_names)

    # Missing trong MySQL
    missing_in_mysql = contract_names - actual_names
    for m in missing_in_mysql:
        errors.append(f"[MySQL] Column `{m}` declared trong contract nhưng KHÔNG có trong MySQL")

    # Có trong MySQL mà contract không declare → chỉ warn (drift detection)
    extra_in_mysql = actual_names - contract_names
    for e in extra_in_mysql:
        errors.append(f"[MySQL] Column `{e}` có trong MySQL nhưng KHÔNG có trong contract (drift!)")

    # Type compatibility
    cols_by_name = {c["name"]: c for c in cols}
    for cf in contract.schema_fields:
        if cf.name not in cols_by_name:
            continue
        mysql_col = cols_by_name[cf.name]
        if not types_compatible(cf.type, mysql_col["type"]):
            errors.append(
                f"[MySQL] Column `{cf.name}` type mismatch: "
                f"contract={cf.type} vs mysql={mysql_col['type']}"
            )
        # Nullable mismatch
        if cf.nullable != mysql_col["nullable"]:
            errors.append(
                f"[MySQL] Column `{cf.name}` nullable mismatch: "
                f"contract={cf.nullable} vs mysql={mysql_col['nullable']}"
            )

    return errors


def check_schema_registry(contract: ContractV1, registry_url: str) -> List[str]:
    """Check Avro đã đăng ký chưa. WARN-only (không fail)."""
    try:
        import urllib.request
        subject = f"shopvn.{contract.producer.table}-value"
        url = f"{registry_url.rstrip('/')}/subjects"
        resp = urllib.request.urlopen(url, timeout=5)
        import json as _json
        subjects = _json.loads(resp.read())
        if subject not in subjects:
            return [f"[SchemaRegistry] WARN: subject `{subject}` chưa đăng ký. "
                    f"Chạy `make contracts-publish` để tạo."]
        return []
    except Exception as e:
        return [f"[SchemaRegistry] WARN: không kiểm tra được — {e}"]


# ============================================================
# Main CLI
# ============================================================

def validate_one(
    contract_path: Path,
    mysql_cfg: dict,
    registry_url: Optional[str],
    skip_mysql: bool = False,
) -> Tuple[bool, List[str]]:
    """Validate 1 contract. Return (ok, error_messages)."""
    errors = []

    # 1. YAML schema validation TRƯỚC (catch missing fields cleanly)
    try:
        import yaml as _yaml
        with open(contract_path, encoding="utf-8") as f:
            raw_data = _yaml.safe_load(f)
    except Exception as e:
        return False, [f"YAML load failed: {e}"]

    schema_errors = validate_against_json_schema(raw_data)
    if schema_errors:
        # Schema invalid → không thể parse, return ngay
        return False, schema_errors

    try:
        contract = load_contract(contract_path)
    except ContractError as e:
        return False, [f"Load failed: {e}"]

    # 2. YAML schema rebuild (đã validate ở trên nhưng add to errors list)
    yaml_errors = check_yaml_schema(contract)
    if yaml_errors:
        errors.extend(yaml_errors)

    # 2. MySQL alignment
    if not skip_mysql:
        mysql_errors = check_mysql_alignment(contract, mysql_cfg)
        errors.extend(mysql_errors)

    # 3. Schema Registry (warn only)
    if registry_url:
        sr_errors = check_schema_registry(contract, registry_url)
        errors.extend(sr_errors)

    return (not any(not e.startswith("[SchemaRegistry] WARN") for e in errors), errors)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("contracts", nargs="*", help="Contract YAML files. Default: contracts/*.contract.yml")
    parser.add_argument("--all", action="store_true", help="Validate tất cả contracts trong contracts/")
    parser.add_argument("--skip-mysql", action="store_true", help="Skip MySQL cross-check")
    parser.add_argument("--skip-registry", action="store_true", help="Skip Schema Registry check")
    parser.add_argument("--contracts-dir", default="contracts", help="Default contract directory")
    parser.add_argument("--mysql-host", default=os.getenv("MYSQL_HOST", "localhost"))
    parser.add_argument("--mysql-port", type=int, default=int(os.getenv("MYSQL_PORT", "3306")))
    parser.add_argument("--mysql-user", default=os.getenv("MYSQL_USER", "app"))
    parser.add_argument("--mysql-password", default=os.getenv("MYSQL_PASSWORD", "app"))
    parser.add_argument("--registry-url", default=os.getenv("SCHEMA_REGISTRY_URL", "http://localhost:8081"))
    args = parser.parse_args()

    if args.all or not args.contracts:
        paths = find_all_contracts(args.contracts_dir)
        if not paths:
            print(f"Không tìm thấy contracts trong {args.contracts_dir}/")
            sys.exit(1)
    else:
        paths = [Path(p) for p in args.contracts]

    mysql_cfg = {
        "host": args.mysql_host, "port": args.mysql_port,
        "user": args.mysql_user, "password": args.mysql_password,
    }
    registry_url = None if args.skip_registry else args.registry_url

    total_ok = 0
    total_fail = 0

    for path in paths:
        print(f"\n=== Validating: {path} ===")
        ok, msgs = validate_one(path, mysql_cfg, registry_url, args.skip_mysql)
        if ok and not msgs:
            print("  [OK] ALL CHECKS PASSED")
            total_ok += 1
        else:
            # Tách errors vs warns
            errors = [m for m in msgs if "WARN" not in m]
            warns = [m for m in msgs if "WARN" in m]
            if errors:
                print(f"  [FAIL] FAILED ({len(errors)} errors)")
                for e in errors:
                    print(f"    - {e}")
                total_fail += 1
            else:
                print("  [OK] PASSED (with warnings)")
                total_ok += 1
            for w in warns:
                print(f"    [WARN] {w}")

    print(f"\n=== Summary: {total_ok} OK, {total_fail} FAIL ===")
    sys.exit(0 if total_fail == 0 else 1)


if __name__ == "__main__":
    main()
