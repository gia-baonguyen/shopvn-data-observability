"""
============================================================
Contract Diff — Breaking change detection
============================================================
So sánh 2 versions của 1 contract:
  - HEAD (main branch)
  - WORKING (PR branch)

Classify mỗi change:
  BREAKING   — remove column, narrow type, remove enum value, tighten constraint
  WARNING    — change SLA target, change owner, change consumers
  ADDITIVE   — add nullable column, widen type, add enum value, add field doc

Cách chạy:
    # So sánh git HEAD vs working
    python -m tools.contracts.diff contracts/orders.contract.yml

    # So sánh 2 files trực tiếp
    python -m tools.contracts.diff old.yml new.yml

    # Git-style (old@ref:path new@ref:path)
    python -m tools.contracts.diff contracts/orders.contract.yml@main contracts/orders.contract.yml@HEAD

Exit code: 0 = no breaking changes, 1 = có breaking, 2 = error.
============================================================
"""

import argparse
import subprocess
import sys
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import List, Optional, Tuple

from .loader import (
    ContractError,
    ContractV1,
    Field,
    load_contract,
    load_contract_from_string,
)


# ============================================================
# Change classification
# ============================================================

class Severity(Enum):
    BREAKING = "BREAKING"
    WARNING = "WARNING"
    ADDITIVE = "ADDITIVE"


@dataclass
class Change:
    severity: Severity
    category: str         # "schema.field" | "metadata" | "sla" | ...
    description: str

    def __str__(self) -> str:
        icon = {Severity.BREAKING: "✗", Severity.WARNING: "⚠", Severity.ADDITIVE: "+"}[self.severity]
        return f"  [{self.severity.value:8s}] {icon} {self.category}: {self.description}"


# ============================================================
# Type comparison helpers
# ============================================================

NUMERIC_BASE_TYPES = ("tinyint", "smallint", "int", "bigint", "decimal", "numeric")
STRING_BASE_TYPES = ("char", "varchar", "text")


def is_type_widened(old_type: str, new_type: str) -> bool:
    """Check old → new là widen (non-breaking).

    Examples non-breaking:
      int → bigint     (numeric width up)
      varchar(50) → varchar(200)  (string capacity up)
      decimal(10,2) → decimal(12,2)  (precision up, scale same)
    """
    if old_type == new_type:
        return True

    from .loader import Field as F
    old_f = F(name="_", type=old_type)
    new_f = F(name="_", type=new_type)

    if old_f.base_type != new_f.base_type:
        # Check numeric promotion: int → bigint, smallint → int, etc.
        order = list(NUMERIC_BASE_TYPES)
        if old_f.base_type in order and new_f.base_type in order:
            return order.index(old_f.base_type) < order.index(new_f.base_type)
        return False

    # Same base type → check params (capacity)
    op, np = old_f.type_params, new_f.type_params
    if not op and not np:
        return True
    if len(op) != len(np):
        return False
    # Mọi param mới >= cũ
    return all(n >= o for o, n in zip(op, np))


def is_type_narrowed(old_type: str, new_type: str) -> bool:
    return is_type_widened(new_type, old_type) and old_type != new_type


# ============================================================
# Field-level diff
# ============================================================

def diff_field(old: Field, new: Field) -> List[Change]:
    """Compare 1 field giữa 2 versions."""
    changes = []
    prefix = f"field `{old.name}`"

    # Type change
    if old.type != new.type:
        if is_type_widened(old.type, new.type):
            changes.append(Change(Severity.ADDITIVE, "schema.field",
                                  f"{prefix} type widened: {old.type} → {new.type}"))
        elif is_type_narrowed(old.type, new.type):
            changes.append(Change(Severity.BREAKING, "schema.field",
                                  f"{prefix} type NARROWED: {old.type} → {new.type}"))
        else:
            changes.append(Change(Severity.BREAKING, "schema.field",
                                  f"{prefix} type changed incompatibly: {old.type} → {new.type}"))

    # Nullable
    if old.nullable != new.nullable:
        if not old.nullable and new.nullable:
            changes.append(Change(Severity.ADDITIVE, "schema.field",
                                  f"{prefix} nullable: false → true (consumers may see NULLs now)"))
        else:
            changes.append(Change(Severity.BREAKING, "schema.field",
                                  f"{prefix} nullable: true → false (NOT NULL constraint added)"))

    # Enum values
    if old.is_enum and new.is_enum:
        old_vals = set(old.values or [])
        new_vals = set(new.values or [])
        removed = old_vals - new_vals
        added = new_vals - old_vals
        for v in sorted(removed):
            changes.append(Change(Severity.BREAKING, "schema.field",
                                  f"{prefix} enum value REMOVED: `{v}`"))
        for v in sorted(added):
            changes.append(Change(Severity.ADDITIVE, "schema.field",
                                  f"{prefix} enum value added: `{v}`"))

    # References (FK) — change of FK is breaking
    if old.references != new.references:
        changes.append(Change(Severity.BREAKING, "schema.field",
                              f"{prefix} FK reference changed: {old.references} → {new.references}"))

    # PII flag
    if old.pii != new.pii:
        if not old.pii and new.pii:
            changes.append(Change(Severity.WARNING, "schema.field",
                                  f"{prefix} marked as PII (consumers must apply masking)"))
        else:
            changes.append(Change(Severity.WARNING, "schema.field",
                                  f"{prefix} no longer PII (review masking policy)"))

    return changes


# ============================================================
# Contract-level diff
# ============================================================

def diff_contracts(old: ContractV1, new: ContractV1) -> List[Change]:
    """Full diff giữa 2 versions."""
    changes = []

    # Metadata
    if old.metadata.name != new.metadata.name:
        changes.append(Change(Severity.BREAKING, "metadata",
                              f"name changed: {old.metadata.name} → {new.metadata.name}"))
    if old.metadata.owner != new.metadata.owner:
        changes.append(Change(Severity.WARNING, "metadata",
                              f"owner changed: {old.metadata.owner} → {new.metadata.owner}"))
    if old.metadata.version == new.metadata.version:
        changes.append(Change(Severity.WARNING, "metadata",
                              f"version unchanged: {old.metadata.version} (bump khi có changes!)"))

    # Producer
    if old.producer.system != new.producer.system:
        changes.append(Change(Severity.BREAKING, "producer",
                              f"system changed: {old.producer.system} → {new.producer.system}"))
    if old.producer.table != new.producer.table:
        changes.append(Change(Severity.BREAKING, "producer",
                              f"table changed: {old.producer.table} → {new.producer.table}"))

    # Primary key
    if old.primary_key != new.primary_key:
        changes.append(Change(Severity.BREAKING, "schema.primary_key",
                              f"PK changed: {old.primary_key} → {new.primary_key}"))

    # Fields
    old_by_name = {f.name: f for f in old.schema_fields}
    new_by_name = {f.name: f for f in new.schema_fields}

    # Removed fields
    for name in old_by_name.keys() - new_by_name.keys():
        changes.append(Change(Severity.BREAKING, "schema.field",
                              f"field `{name}` REMOVED"))

    # Added fields
    for name in new_by_name.keys() - old_by_name.keys():
        f = new_by_name[name]
        severity = Severity.ADDITIVE if f.nullable else Severity.BREAKING
        note = "" if f.nullable else " (NOT NULL → existing rows fail!)"
        changes.append(Change(severity, "schema.field",
                              f"field `{name}` added{note}"))

    # Modified fields
    for name in old_by_name.keys() & new_by_name.keys():
        changes.extend(diff_field(old_by_name[name], new_by_name[name]))

    # SLA
    old_sla = old.sla
    new_sla = new.sla
    if (old_sla.freshness_minutes != new_sla.freshness_minutes
            and old_sla.freshness_minutes is not None
            and new_sla.freshness_minutes is not None):
        if new_sla.freshness_minutes < old_sla.freshness_minutes:
            changes.append(Change(Severity.WARNING, "sla",
                                  f"freshness tightened: {old_sla.freshness_minutes}m → "
                                  f"{new_sla.freshness_minutes}m (may break SLA reports)"))
        else:
            changes.append(Change(Severity.WARNING, "sla",
                                  f"freshness relaxed: {old_sla.freshness_minutes}m → "
                                  f"{new_sla.freshness_minutes}m"))

    if (old_sla.completeness_pct != new_sla.completeness_pct
            and old_sla.completeness_pct is not None
            and new_sla.completeness_pct is not None):
        changes.append(Change(Severity.WARNING, "sla",
                              f"completeness target: {old_sla.completeness_pct}% → "
                              f"{new_sla.completeness_pct}%"))

    # Consumers — adding/removing
    old_teams = {c.team for c in old.consumers}
    new_teams = {c.team for c in new.consumers}
    for t in new_teams - old_teams:
        changes.append(Change(Severity.WARNING, "consumers",
                              f"new consumer team: `{t}` (review SLA impact)"))
    for t in old_teams - new_teams:
        changes.append(Change(Severity.WARNING, "consumers",
                              f"consumer team removed: `{t}` (may need notify)"))

    return changes


# ============================================================
# Git integration
# ============================================================

def parse_ref(spec: str) -> Tuple[str, Optional[str]]:
    """Parse 'path' or 'path@ref' → (path, ref)."""
    if "@" in spec:
        path, ref = spec.rsplit("@", 1)
        return path, ref
    return spec, None


def git_show(path: str, ref: str) -> Optional[str]:
    """git show ref:path → file content. None nếu fail."""
    try:
        result = subprocess.run(
            ["git", "show", f"{ref}:{path}"],
            capture_output=True, text=True, check=False,
            encoding="utf-8",
        )
        if result.returncode != 0:
            return None
        return result.stdout
    except FileNotFoundError:
        return None  # git not installed


def load_at_ref(spec: str) -> Optional[ContractV1]:
    """Load contract từ path or path@ref. None nếu git ref không tồn tại."""
    path, ref = parse_ref(spec)
    if ref is None:
        return load_contract(path)
    text = git_show(path, ref)
    if text is None:
        return None
    return load_contract_from_string(text)


# ============================================================
# Main CLI
# ============================================================

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("args", nargs="*",
                        help="Either 1 file (compare HEAD vs working), 2 files, "
                             "or path@ref pair")
    parser.add_argument("--no-color", action="store_true")
    parser.add_argument("--summary-only", action="store_true",
                        help="In ra summary, không show từng change")
    args = parser.parse_args()

    if len(args.args) == 1:
        # path → compare git HEAD vs working
        path = args.args[0]
        old_contract = load_at_ref(f"{path}@HEAD")
        if old_contract is None:
            print(f"⚠ Không tìm thấy {path} ở HEAD — treat as new contract (no breaking)")
            try:
                load_contract(path)
                print("✓ New contract is valid")
                sys.exit(0)
            except Exception as e:
                print(f"✗ {e}")
                sys.exit(2)
        try:
            new_contract = load_contract(path)
        except ContractError as e:
            print(f"✗ Load working failed: {e}")
            sys.exit(2)
    elif len(args.args) == 2:
        old_contract = load_at_ref(args.args[0])
        new_contract = load_at_ref(args.args[1])
        if old_contract is None or new_contract is None:
            print(f"✗ Load failed (check refs/paths)")
            sys.exit(2)
    else:
        parser.print_help()
        sys.exit(2)

    print(f"\n=== Diff: {old_contract.metadata.name} v{old_contract.metadata.version} → "
          f"v{new_contract.metadata.version} ===\n")

    changes = diff_contracts(old_contract, new_contract)

    if not changes:
        print("  ✓ No changes detected")
        sys.exit(0)

    breaking = [c for c in changes if c.severity == Severity.BREAKING]
    warnings = [c for c in changes if c.severity == Severity.WARNING]
    additive = [c for c in changes if c.severity == Severity.ADDITIVE]

    if not args.summary_only:
        for group_name, group in [("BREAKING", breaking), ("WARNING", warnings), ("ADDITIVE", additive)]:
            if group:
                print(f"--- {group_name} ({len(group)}) ---")
                for c in group:
                    print(c)

    print(f"\n=== Summary: {len(breaking)} breaking, {len(warnings)} warnings, "
          f"{len(additive)} additive ===")

    if breaking:
        print(f"\n✗ BREAKING CHANGES DETECTED. Approvers required: "
              f"{new_contract.breaking_changes.requires_approval or '<none configured>'}")
        sys.exit(1)
    elif warnings:
        print("\n⚠ WARNINGS only — review carefully but no blockers")
        sys.exit(0)
    else:
        print("\n✓ All changes are additive — safe to merge")
        sys.exit(0)


if __name__ == "__main__":
    main()
