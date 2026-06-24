"""
============================================================
Generate Great Expectations suite từ contracts
============================================================
Mỗi contract → 1 file JSON suite trong:
  great_expectations/expectations/<entity>_contract_suite.json

Expectations generated:
  - expect_column_to_exist        (mọi field)
  - expect_column_values_to_not_be_null    (nullable=false)
  - expect_column_values_to_be_unique      (PK)
  - expect_column_values_to_be_in_set      (enum)
  - expect_column_values_to_be_between     (constraint dạng "> 0")

Cách chạy:
    python -m tools.contracts.generate_ge_suite --all
============================================================
"""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

from .loader import ContractV1, Field, find_all_contracts, load_contract


# ============================================================
# Constraint parsing
# ============================================================

def parse_numeric_constraint(constraint: str) -> Dict[str, Any]:
    """Parse '> 0' → {'min_value': 1, ...}. Returns {} if can't parse."""
    s = constraint.strip()

    m = re.match(r"^>\s*(-?\d+(?:\.\d+)?)$", s)
    if m:
        val = float(m.group(1))
        # Strict greater → min_value slightly above
        return {"min_value": val, "strict_min": True}

    m = re.match(r"^>=\s*(-?\d+(?:\.\d+)?)$", s)
    if m:
        return {"min_value": float(m.group(1)), "strict_min": False}

    m = re.match(r"^<\s*(-?\d+(?:\.\d+)?)$", s)
    if m:
        return {"max_value": float(m.group(1)), "strict_max": True}

    m = re.match(r"^<=\s*(-?\d+(?:\.\d+)?)$", s)
    if m:
        return {"max_value": float(m.group(1)), "strict_max": False}

    return {}


# ============================================================
# Build expectations list
# ============================================================

def _exp(expectation_type: str, **kwargs: Any) -> Dict[str, Any]:
    return {"expectation_type": expectation_type, "kwargs": kwargs}


def build_expectations(contract: ContractV1) -> List[Dict[str, Any]]:
    """Generate list expectations cho 1 contract."""
    exps: List[Dict[str, Any]] = []
    pk_set = set(contract.primary_key)

    for f in contract.schema_fields:
        # 1. Column exists
        exps.append(_exp("expect_column_to_exist", column=f.name))

        # 2. NOT NULL (cho non-nullable)
        if not f.nullable:
            exps.append(_exp("expect_column_values_to_not_be_null", column=f.name))

        # 3. Unique cho PK columns
        if f.name in pk_set:
            exps.append(_exp("expect_column_values_to_be_unique", column=f.name))

        # 4. Enum → accepted values
        if f.is_enum and f.values:
            exps.append(_exp(
                "expect_column_values_to_be_in_set",
                column=f.name,
                value_set=list(f.values),
            ))

        # 5. Constraint → numeric bounds
        if f.constraint:
            bounds = parse_numeric_constraint(f.constraint)
            if bounds:
                exps.append(_exp(
                    "expect_column_values_to_be_between",
                    column=f.name,
                    **bounds,
                ))

    # 6. Row count sanity check
    exps.append(_exp(
        "expect_table_row_count_to_be_between",
        min_value=1, max_value=100_000_000,
    ))

    return exps


def build_suite(contract: ContractV1) -> Dict[str, Any]:
    """Build full GE suite dict."""
    suite_name = f"{contract.metadata.name}_contract_suite"
    return {
        "data_asset_type": "Dataset",
        "expectation_suite_name": suite_name,
        "expectations": build_expectations(contract),
        "ge_cloud_id": None,
        "meta": {
            "contract": {
                "name": contract.metadata.name,
                "version": contract.metadata.version,
                "owner": contract.metadata.owner,
            },
            "auto_generated": True,
            "notes": (
                f"Auto-generated từ contracts/{contract.metadata.name}.contract.yml "
                f"v{contract.metadata.version}. KHÔNG EDIT TRỰC TIẾP."
            ),
        },
    }


# ============================================================
# Write suite
# ============================================================

def write_suite(contract: ContractV1, output_dir: Path) -> Path:
    suite = build_suite(contract)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"{contract.metadata.name}_contract_suite.json"
    with output_path.open("w", encoding="utf-8") as f:
        json.dump(suite, f, indent=2, ensure_ascii=False)
    return output_path


# ============================================================
# CLI
# ============================================================

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("contracts", nargs="*")
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--contracts-dir", default="contracts")
    parser.add_argument(
        "--output-dir",
        default="great_expectations/expectations",
    )
    args = parser.parse_args()

    if args.all or not args.contracts:
        paths = find_all_contracts(args.contracts_dir)
    else:
        paths = [Path(p) for p in args.contracts]

    output_dir = Path(args.output_dir)
    success = 0
    for path in paths:
        try:
            contract = load_contract(path)
            out = write_suite(contract, output_dir)
            n_exp = len(build_expectations(contract))
            print(f"✓ {path.name} → {out.name} ({n_exp} expectations)")
            success += 1
        except Exception as e:
            print(f"✗ {path.name}: {e}")

    print(f"\nTotal: {success}/{len(paths)} suites generated")
    sys.exit(0 if success == len(paths) else 1)


if __name__ == "__main__":
    main()
