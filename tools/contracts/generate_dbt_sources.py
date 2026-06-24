"""
============================================================
Generate dbt sources.yml từ contracts
============================================================
Convert ContractV1 → dbt source block với tests:
  - PK columns: unique + not_null
  - NOT NULL columns: not_null
  - Enum columns: accepted_values
  - FK columns: relationships

Output: dbt/models/staging/sources.yml (replace toàn bộ)

Cách chạy:
    python -m tools.contracts.generate_dbt_sources --all

DO NOT EDIT sources.yml DIRECTLY — sửa contract YAML thay vào đó.
============================================================
"""

import argparse
import sys
from pathlib import Path
from typing import Any, Dict, List

import yaml

from .loader import ContractV1, Field, find_all_contracts, load_contract


# ============================================================
# Build dbt source block
# ============================================================

def _build_field_tests(field: Field, pk_set: set) -> List:
    """Build list of dbt tests cho 1 column."""
    tests: List[Any] = []

    if field.name in pk_set:
        tests.append("unique")
        tests.append("not_null")
    elif not field.nullable:
        tests.append("not_null")

    if field.is_enum and field.values:
        tests.append({"accepted_values": {"values": list(field.values)}})

    if field.references:
        ref_table, ref_col = field.references.split(".", 1)
        # dbt format: source('raw', 'raw_orders').user_id
        tests.append({
            "relationships": {
                "to": f"source('raw', 'raw_{ref_table}')",
                "field": ref_col,
            }
        })

    return tests


def _warehouse_table_name(contract: ContractV1) -> str:
    """Tên bảng tại warehouse — convention `raw_<entity>`."""
    return f"raw_{contract.metadata.name}"


def build_dbt_source_block(contracts: List[ContractV1]) -> Dict[str, Any]:
    """Convert list contracts → dbt sources.yml dict (toàn bộ file).

    Wraps tất cả contracts thành 1 source group (`raw`).
    """
    tables = []
    for c in contracts:
        pk_set = set(c.primary_key)
        cols = []
        for f in c.schema_fields:
            col_def: Dict[str, Any] = {"name": f.name}
            if f.description:
                col_def["description"] = f.description
            tests = _build_field_tests(f, pk_set)
            if tests:
                col_def["tests"] = tests
            cols.append(col_def)

        # Compute freshness from contract SLA — convert minutes → hours
        # dbt freshness chỉ support hour/day units
        freshness_min = c.sla.freshness_minutes
        if freshness_min and freshness_min < 60:
            # SLA < 1h: cảnh báo loose (1h warn, 4h error)
            warn_h, error_h = 1, 4
        elif freshness_min:
            warn_h = max(1, freshness_min // 60)
            error_h = warn_h * 2
        else:
            warn_h, error_h = 25, 48  # default

        tables.append({
            "name": _warehouse_table_name(c),
            "description": (
                f"Auto-generated từ contract `{c.metadata.name}` "
                f"v{c.metadata.version} (owner: {c.metadata.owner})"
            ),
            "freshness": {
                "warn_after": {"count": warn_h, "period": "hour"},
                "error_after": {"count": error_h, "period": "hour"},
            },
            "loaded_at_field": "ingested_at",
            "columns": cols,
        })

    return {
        "version": 2,
        "sources": [
            {
                "name": "raw",
                "schema": "raw",
                "database": "warehouse",
                "description": "Raw layer — replicated from MySQL OLTP via Debezium CDC. "
                               "Auto-generated từ contracts/.",
                "tables": tables,
            }
        ],
    }


# ============================================================
# Write sources.yml
# ============================================================

HEADER_COMMENT = """# ============================================================
# AUTO-GENERATED từ contracts/ — DO NOT EDIT TRỰC TIẾP!
# ============================================================
# Sửa file này → tự động bị overwrite ở `make contracts-generate`.
# Để thay đổi schema: sửa contracts/<entity>.contract.yml.
#
# Sinh ra bởi: python -m tools.contracts.generate_dbt_sources
# ============================================================

"""


def write_sources_yml(contracts: List[ContractV1], output_path: Path) -> None:
    block = build_dbt_source_block(contracts)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as f:
        f.write(HEADER_COMMENT)
        yaml.safe_dump(block, f, sort_keys=False, allow_unicode=True, default_flow_style=False)


# ============================================================
# CLI
# ============================================================

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--contracts-dir", default="contracts")
    parser.add_argument(
        "--output",
        default="dbt/models/staging/sources.yml",
        help="Output path. Default replace dbt sources.yml chính.",
    )
    parser.add_argument(
        "--also-generated",
        action="store_true",
        help="Cũng output bản copy vào contracts/_generated/sources_generated.yml",
    )
    args = parser.parse_args()

    paths = find_all_contracts(args.contracts_dir)
    if not paths:
        print(f"Không tìm thấy contracts trong {args.contracts_dir}/")
        sys.exit(1)

    contracts = [load_contract(p) for p in paths]

    output_path = Path(args.output)
    write_sources_yml(contracts, output_path)
    print(f"✓ Generated: {output_path} ({len(contracts)} sources)")

    if args.also_generated:
        copy_path = Path(args.contracts_dir) / "_generated" / "sources_generated.yml"
        write_sources_yml(contracts, copy_path)
        print(f"✓ Also at: {copy_path}")


if __name__ == "__main__":
    main()
