"""
============================================================
Policy Engine — Check governance policies + write violations
============================================================
Đọc governance/policies/*.yml → execute từng policy → write
violations vào audit.policy_violations.

Hỗ trợ 4 policy types (Sprint 3 MVP):
  1. forbidden_columns       — Check PII in target files (no-pii-in-marts)
  2. audit_coverage          — PII tables phải có trigger (audit-required)
  3. field_attribute_required — Contract field phải có attribute (masking-coverage)
  4. ticket_sla              — GDPR ticket SLA (gdpr-staleness)

Usage:
  python -m tools.governance.check_policies --all
  python -m tools.governance.check_policies --policy no-pii-in-marts
  python -m tools.governance.check_policies --dry-run    (không write violations)
============================================================
"""

import argparse
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

import psycopg2
import yaml


# ============================================================
# Types
# ============================================================

@dataclass
class Violation:
    policy_name: str
    severity: str           # error | warn | info
    target: str             # vd: "dbt/models/marts/fct_orders.sql:42" hoặc "schema.table"
    description: str
    remediation: Optional[str] = None
    metadata: Dict = field(default_factory=dict)


# ============================================================
# Postgres helper
# ============================================================

def pg_conn(host: str, user: str, password: str, db: str):
    return psycopg2.connect(host=host, port=5432, user=user, password=password, database=db)


# ============================================================
# Policy checkers — mỗi rule type 1 function
# ============================================================

def check_forbidden_columns(
    policy: dict,
    contracts_dir: Path,
    project_root: Path,
) -> List[Violation]:
    """no-pii-in-marts: tìm PII column references trong dbt marts files."""
    violations = []

    # Build PII column map từ contracts
    forbid_classifs = set(policy["rule"]["forbid_classifications"])
    pii_columns: Dict[str, str] = {}  # column_name → classification
    for yml in contracts_dir.glob("*.contract.yml"):
        c = yaml.safe_load(yml.read_text(encoding="utf-8"))
        table = c["producer"]["table"]
        for f in c["schema"]["fields"]:
            classif = f.get("classification", "internal")
            if classif in forbid_classifs:
                pii_columns[f["name"]] = classif

    # Glob target files
    target_pattern = policy["rule"]["target_pattern"]
    target_files = list(project_root.glob(target_pattern))

    # Exemption rules (simplistic — check substring patterns)
    unless_rules = policy["rule"].get("unless", [])
    safe_prefixes = []
    via_masked_view_ok = False
    for u in unless_rules:
        if "column_in_select_starts_with" in u:
            safe_prefixes.extend(u["column_in_select_starts_with"])
        if u.get("via_masked_view"):
            via_masked_view_ok = True

    for tf in target_files:
        try:
            content = tf.read_text(encoding="utf-8")
        except Exception:
            continue
        lines = content.split("\n")

        # Skip nếu file đã reference masked view (heuristic)
        if via_masked_view_ok and re.search(r"_masked\b", content):
            continue

        for col, classif in pii_columns.items():
            # Tìm reference của column (heuristic: word boundary)
            pattern = re.compile(rf"\b{re.escape(col)}\b")
            for lineno, line in enumerate(lines, 1):
                if not pattern.search(line):
                    continue
                # Check if safe (wrapped in md5/regexp_replace etc.)
                is_safe = any(prefix in line for prefix in safe_prefixes)
                if is_safe:
                    continue
                violations.append(Violation(
                    policy_name=policy["metadata"]["name"],
                    severity=policy["severity"],
                    target=f"{tf.relative_to(project_root)}:{lineno}",
                    description=policy["violation_message"].format(
                        column=col, classification=classif,
                        target=str(tf.relative_to(project_root)), table="(unknown)",
                    ),
                    remediation=policy.get("remediation"),
                    metadata={"column": col, "classification": classif, "line": lineno},
                ))
                break  # 1 violation per file per column
    return violations


def check_audit_coverage(policy: dict, pg) -> List[Violation]:
    """audit-required: PII tables phải có trigger."""
    violations = []
    with pg.cursor() as cur:
        # Tables có PII
        cur.execute("""
            SELECT DISTINCT schema_name, table_name,
                   array_agg(column_name) AS pii_cols
            FROM audit.pii_columns_registry
            GROUP BY schema_name, table_name
        """)
        pii_tables = cur.fetchall()

        # Tables có trigger
        cur.execute("""
            SELECT event_object_schema, event_object_table
            FROM information_schema.triggers
            WHERE trigger_name LIKE 'trg_audit_%_write'
        """)
        tabled_with_trigger = {(r[0], r[1]) for r in cur.fetchall()}

    for schema, table, pii_cols in pii_tables:
        if (schema, table) in tabled_with_trigger:
            continue
        violations.append(Violation(
            policy_name=policy["metadata"]["name"],
            severity=policy["severity"],
            target=f"{schema}.{table}",
            description=policy["violation_message"].format(
                schema=schema, table=table, pii_columns=", ".join(pii_cols),
            ),
            remediation=policy.get("remediation", "").format(schema=schema, table=table),
            metadata={"schema": schema, "table": table, "pii_columns": pii_cols},
        ))
    return violations


def check_field_attribute_required(policy: dict, contracts_dir: Path) -> List[Violation]:
    """masking-coverage: PII field phải có masking_policy != none."""
    violations = []
    rule = policy["rule"]
    target_classifs = set(rule["for_each_field_with"]["classification"])
    require_field = rule["require_field"]
    forbidden_value = rule.get("require_not_value")

    for yml in contracts_dir.glob("*.contract.yml"):
        c = yaml.safe_load(yml.read_text(encoding="utf-8"))
        table = c["producer"]["table"]
        for f in c["schema"]["fields"]:
            classif = f.get("classification", "internal")
            if classif not in target_classifs:
                continue
            value = f.get(require_field, "none")
            if value == forbidden_value or value is None:
                violations.append(Violation(
                    policy_name=policy["metadata"]["name"],
                    severity=policy["severity"],
                    target=f"contracts/{yml.name}#{f['name']}",
                    description=policy["violation_message"].format(
                        table=table, column=f["name"], classification=classif,
                    ),
                    remediation=policy.get("remediation", "").format(
                        table=table, column=f["name"], classification=classif,
                    ),
                    metadata={"column": f["name"], "classification": classif,
                              "current_value": value},
                ))
    return violations


def check_ticket_sla(policy: dict, pg) -> List[Violation]:
    """gdpr-staleness: tickets pending > 72h."""
    violations = []
    max_age_hours = policy["rule"]["max_age_hours"]
    with pg.cursor() as cur:
        cur.execute("""
            SELECT ticket_id, user_id,
                   EXTRACT(EPOCH FROM (NOW() - requested_at)) / 3600 AS age_hours,
                   status
            FROM audit.gdpr_log
            WHERE status IN ('pending', 'in_progress')
              AND requested_at < NOW() - (%s || ' hours')::interval
        """, (max_age_hours,))
        rows = cur.fetchall()
    for ticket_id, user_id, age_hours, status in rows:
        violations.append(Violation(
            policy_name=policy["metadata"]["name"],
            severity=policy["severity"],
            target=f"gdpr_log:{ticket_id}",
            description=policy["violation_message"].format(
                ticket_id=ticket_id, user_id=user_id, age_hours=round(age_hours, 1),
            ),
            remediation=policy.get("remediation"),
            metadata={"ticket_id": ticket_id, "user_id": user_id,
                      "age_hours": round(age_hours, 1), "status": status},
        ))
    return violations


# ============================================================
# Main orchestration
# ============================================================

CHECKERS = {
    "forbidden_columns": check_forbidden_columns,
    "audit_coverage": check_audit_coverage,
    "field_attribute_required": check_field_attribute_required,
    "ticket_sla": check_ticket_sla,
}


def write_violations_to_db(pg, violations: List[Violation]):
    """Insert violations vào audit.policy_violations."""
    if not violations:
        return 0
    import json
    with pg.cursor() as cur:
        # Mark existing unresolved violations of these policies as resolved first,
        # so we get a fresh list (avoid duplicate accumulation across runs).
        policy_names = list(set(v.policy_name for v in violations))
        cur.execute(
            "UPDATE audit.policy_violations "
            "SET resolved=TRUE, resolved_at=NOW(), resolved_by='check_policies-rerun' "
            "WHERE policy_name = ANY(%s) AND NOT resolved",
            (policy_names,),
        )

        for v in violations:
            cur.execute("""
                INSERT INTO audit.policy_violations
                (policy_name, severity, target, description, resolved)
                VALUES (%s, %s, %s, %s, FALSE)
            """, (v.policy_name, v.severity, v.target, v.description))
    pg.commit()
    return len(violations)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--policy", help="Run only this policy name")
    parser.add_argument("--policies-dir", default="governance/policies")
    parser.add_argument("--contracts-dir", default="contracts")
    parser.add_argument("--project-root", default=".")
    parser.add_argument("--postgres-host", default="localhost")
    parser.add_argument("--postgres-user", default="postgres")
    parser.add_argument("--postgres-password", default="postgres")
    parser.add_argument("--postgres-db", default="warehouse")
    parser.add_argument("--dry-run", action="store_true",
                        help="Không write violations vào DB")
    args = parser.parse_args()

    policies_dir = Path(args.policies_dir)
    contracts_dir = Path(args.contracts_dir)
    project_root = Path(args.project_root)

    # Load policies
    policy_files = sorted(policies_dir.glob("*.yml"))
    if args.policy:
        policy_files = [p for p in policy_files if p.stem == args.policy]
        if not policy_files:
            print(f"[ERR] Policy {args.policy} not found")
            sys.exit(1)

    print(f"[*] Loaded {len(policy_files)} policies")

    # Connect Postgres (cho audit_coverage + ticket_sla + write violations)
    try:
        pg = pg_conn(args.postgres_host, args.postgres_user, args.postgres_password, args.postgres_db)
    except Exception as e:
        print(f"[WARN] Postgres unreachable: {e}")
        pg = None

    all_violations: List[Violation] = []
    for pf in policy_files:
        policy = yaml.safe_load(pf.read_text(encoding="utf-8"))
        if not policy.get("enabled", True):
            print(f"  [SKIP] {policy['metadata']['name']} (disabled)")
            continue

        rule_type = policy["rule"]["type"]
        checker = CHECKERS.get(rule_type)
        if not checker:
            print(f"  [SKIP] {policy['metadata']['name']} (unknown rule type: {rule_type})")
            continue

        try:
            if rule_type == "forbidden_columns":
                v = checker(policy, contracts_dir, project_root)
            elif rule_type == "audit_coverage":
                if not pg:
                    print(f"  [SKIP] {policy['metadata']['name']} (postgres required)")
                    continue
                v = checker(policy, pg)
            elif rule_type == "field_attribute_required":
                v = checker(policy, contracts_dir)
            elif rule_type == "ticket_sla":
                if not pg:
                    print(f"  [SKIP] {policy['metadata']['name']} (postgres required)")
                    continue
                v = checker(policy, pg)

            severity = policy["severity"]
            count = len(v)
            tag = "OK" if count == 0 else "FAIL"
            print(f"  [{tag}] {policy['metadata']['name']:25s} → {count} violations ({severity})")
            all_violations.extend(v)
        except Exception as e:
            print(f"  [ERROR] {policy['metadata']['name']}: {e}")

    # Write to DB
    if pg and not args.dry_run:
        written = write_violations_to_db(pg, all_violations)
        print(f"\n[OK] Wrote {written} violations to audit.policy_violations")
    elif args.dry_run:
        print(f"\n[DRY-RUN] Would write {len(all_violations)} violations")

    if pg:
        pg.close()

    # Detail print
    if all_violations:
        print("\n=== Violations detail ===")
        for v in all_violations[:20]:
            print(f"\n  [{v.severity.upper()}] {v.policy_name}")
            print(f"  Target: {v.target}")
            print(f"  → {v.description.strip().splitlines()[0]}")

    # Exit code
    has_errors = any(v.severity == "error" for v in all_violations)
    sys.exit(1 if has_errors else 0)


if __name__ == "__main__":
    main()
