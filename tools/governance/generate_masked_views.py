"""
============================================================
Masked Views Generator
============================================================
Đọc contracts/*.yml → sinh SQL views áp masking theo role.

Masking policies (theo CLASSIFICATIONS.md):
  none      → raw value (no transform)
  partial   → "abc***@gmail.com", "+8412****890"
  hash      → md5(value) — consistent across rows cho ML join
  full      → NULL

Generated SQL:
  governance/_generated/masked_views.sql
Apply:
  make governance-views-apply

Pattern y hệt tools/contracts/generate_dbt_sources.py.
============================================================
"""

import argparse
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

import yaml


# ============================================================
# Masking SQL templates
# ============================================================

# CASE expression cho mỗi (column, classification, masking_policy)
# session_user check để áp masking khác nhau cho từng role.
MASKING_TEMPLATES = {
    # Email partial: "ab***@domain.com"
    ("email", "partial"): (
        "CASE\n"
        "        WHEN session_user IN ('postgres', 'pii_officer') THEN {col}\n"
        "        WHEN session_user = 'ml_engineer' THEN md5({col})::varchar\n"
        "        ELSE regexp_replace({col}, '^(.{{2}}).*@', '\\1***@')\n"
        "    END AS {col}"
    ),
    # Phone partial: "+8412***890" (giữ 4 đầu, 3 cuối)
    ("phone", "partial"): (
        "CASE\n"
        "        WHEN session_user IN ('postgres', 'pii_officer') THEN {col}\n"
        "        WHEN session_user = 'ml_engineer' THEN md5({col})::varchar\n"
        "        ELSE regexp_replace({col}, '^(.{{4}}).*(.{{3}})$', '\\1***\\2')\n"
        "    END AS {col}"
    ),
    # Generic name partial: "Nguyen V***"
    ("name", "partial"): (
        "CASE\n"
        "        WHEN session_user IN ('postgres', 'pii_officer') THEN {col}\n"
        "        WHEN session_user = 'ml_engineer' THEN md5({col})::varchar\n"
        "        ELSE substring({col} FROM 1 FOR 8) || '***'\n"
        "    END AS {col}"
    ),
    # Generic hash: full hash, mọi role không phải officer thấy md5
    ("any", "hash"): (
        "CASE\n"
        "        WHEN session_user IN ('postgres', 'pii_officer') THEN {col}\n"
        "        ELSE md5({col}::text)::varchar\n"
        "    END AS {col}"
    ),
    # Generic full: NULL cho non-officer
    ("any", "full"): (
        "CASE\n"
        "        WHEN session_user IN ('postgres', 'pii_officer') THEN {col}\n"
        "        ELSE NULL::varchar\n"
        "    END AS {col}"
    ),
}


def get_template(column_name: str, masking_policy: str) -> Optional[str]:
    """Resolve template cho 1 column."""
    if masking_policy in ("none", None):
        return None  # no masking → output column trực tiếp

    # Try specific templates first
    col_lower = column_name.lower()
    if "email" in col_lower and masking_policy == "partial":
        return MASKING_TEMPLATES[("email", "partial")]
    if "phone" in col_lower and masking_policy == "partial":
        return MASKING_TEMPLATES[("phone", "partial")]
    if ("name" in col_lower or "full_name" in col_lower) and masking_policy == "partial":
        return MASKING_TEMPLATES[("name", "partial")]
    # Generic fallbacks
    if masking_policy == "hash":
        return MASKING_TEMPLATES[("any", "hash")]
    if masking_policy == "full":
        return MASKING_TEMPLATES[("any", "full")]
    return None


# ============================================================
# Contract → view SQL
# ============================================================

def contract_to_view_sql(contract: dict, schema: str = "raw") -> str:
    """Generate CREATE VIEW SQL từ 1 contract dict.

    View name: staging.{table}_masked
    Source:    raw.raw_{table}  (CDC ingestion target)
    """
    table = contract["producer"]["table"]
    source_table = f"{schema}.raw_{table}"
    view_name = f"staging.{table}_masked"

    fields = contract["schema"]["fields"]
    select_parts = []

    for field in fields:
        col = field["name"]
        classif = field.get("classification", "internal")
        policy = field.get("masking_policy", "none")

        template = get_template(col, policy)
        if template:
            select_parts.append("    " + template.format(col=col))
        else:
            select_parts.append(f"    {col}")

    select_clause = ",\n".join(select_parts)

    sql = f"""-- ============================================================
-- View: {view_name}
-- Source: {source_table}
-- Generated from: contracts/{contract['metadata']['name']}.contract.yml v{contract['metadata']['version']}
-- Owner: {contract['metadata']['owner']}
-- ============================================================
DROP VIEW IF EXISTS {view_name} CASCADE;

CREATE VIEW {view_name} AS
SELECT
{select_clause}
FROM {source_table};

COMMENT ON VIEW {view_name} IS
    'Auto-generated masked view. Role-based PII masking. DO NOT EDIT.';

-- Grants
GRANT SELECT ON {view_name} TO pii_officer, analyst, ml_engineer;
"""
    return sql


def generate_all(contracts_dir: Path, output: Path) -> int:
    """Generate masked views cho mọi contract có PII fields."""
    contracts = sorted(contracts_dir.glob("*.contract.yml"))

    if not contracts:
        print(f"[ERR] No contracts found in {contracts_dir}")
        return 1

    output_sql = [
        "-- ============================================================",
        "-- AUTO-GENERATED Masked Views",
        f"-- Generated at: {datetime.utcnow().isoformat()}Z",
        "-- DO NOT EDIT — sửa contracts/*.yml + chạy lại generator.",
        "-- ============================================================",
        "",
        "\\c warehouse;",
        "",
    ]

    count_views = 0
    count_skipped = 0

    for yml_path in contracts:
        contract = yaml.safe_load(yml_path.read_text(encoding="utf-8"))
        # Skip contract nào không có PII column
        has_pii = any(
            f.get("pii") or f.get("classification") in ("confidential", "restricted")
            for f in contract["schema"]["fields"]
        )
        if not has_pii:
            print(f"  [SKIP] {yml_path.name} — no PII columns")
            count_skipped += 1
            continue

        view_sql = contract_to_view_sql(contract)
        output_sql.append(view_sql)
        output_sql.append("")
        print(f"  [OK]   {yml_path.name} → staging.{contract['producer']['table']}_masked")
        count_views += 1

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(output_sql), encoding="utf-8")
    print(f"\n[OK] Generated {count_views} views ({count_skipped} skipped) → {output}")
    return 0


def main():
    parser = argparse.ArgumentParser(description="Generate masked views from contracts")
    parser.add_argument("--contracts-dir", default="contracts")
    parser.add_argument("--output", default="governance/_generated/masked_views.sql")
    args = parser.parse_args()

    exit_code = generate_all(Path(args.contracts_dir), Path(args.output))
    raise SystemExit(exit_code)


if __name__ == "__main__":
    main()
