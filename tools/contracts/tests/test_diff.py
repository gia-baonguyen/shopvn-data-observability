"""
Tests cho tools.contracts.diff — breaking change detection.

Run: python -m pytest tools/contracts/tests/test_diff.py -v
"""

import pytest
from tools.contracts.diff import (
    Severity,
    diff_contracts,
    diff_field,
    is_type_widened,
    is_type_narrowed,
)
from tools.contracts.loader import Field, load_contract_from_string


BASE_YAML = """
apiVersion: shopvn/v1
kind: DataContract
metadata:
  name: foo
  version: 1.0.0
  owner: test-team
producer:
  system: mysql
  database: db
  table: foo
schema:
  primary_key: [id]
  fields:
    - {name: id, type: int, nullable: false}
    - {name: amount, type: "decimal(12,2)", nullable: false}
    - {name: status, type: enum, nullable: false, values: [a, b, c]}
"""


def load_modified(modifications: dict):
    """Helper — load BASE_YAML with modifications applied."""
    import yaml
    data = yaml.safe_load(BASE_YAML)
    for path, value in modifications.items():
        # Simple path navigator
        parts = path.split(".")
        obj = data
        for p in parts[:-1]:
            obj = obj[p]
        obj[parts[-1]] = value
    return load_contract_from_string(yaml.safe_dump(data))


# ============================================================
# Type widening helpers
# ============================================================

def test_type_widened_same_type():
    assert is_type_widened("int", "int") is True


def test_type_widened_int_to_bigint():
    assert is_type_widened("int", "bigint") is True


def test_type_widened_smallint_to_int():
    assert is_type_widened("smallint", "int") is True


def test_type_narrowed_bigint_to_int():
    assert is_type_narrowed("bigint", "int") is True


def test_type_widened_varchar_capacity():
    assert is_type_widened("varchar(50)", "varchar(200)") is True


def test_type_narrowed_varchar_capacity():
    assert is_type_narrowed("varchar(200)", "varchar(50)") is True


def test_type_widened_decimal():
    assert is_type_widened("decimal(10,2)", "decimal(12,2)") is True


def test_type_narrowed_decimal():
    assert is_type_narrowed("decimal(12,2)", "decimal(10,2)") is True


def test_type_change_between_bases():
    """varchar → int là incompatible, không widen cũng không narrow."""
    assert is_type_widened("varchar(50)", "int") is False
    assert is_type_narrowed("varchar(50)", "int") is False


# ============================================================
# Field-level diff
# ============================================================

def test_field_no_change():
    old = Field(name="id", type="int", nullable=False)
    new = Field(name="id", type="int", nullable=False)
    changes = diff_field(old, new)
    assert changes == []


def test_field_type_widened_is_additive():
    old = Field(name="amount", type="int", nullable=False)
    new = Field(name="amount", type="bigint", nullable=False)
    changes = diff_field(old, new)
    assert len(changes) == 1
    assert changes[0].severity == Severity.ADDITIVE


def test_field_type_narrowed_is_breaking():
    old = Field(name="amount", type="bigint", nullable=False)
    new = Field(name="amount", type="int", nullable=False)
    changes = diff_field(old, new)
    assert any(c.severity == Severity.BREAKING for c in changes)


def test_field_nullable_loosened_is_additive():
    """Cho phép NULL = relax constraint = additive."""
    old = Field(name="phone", type="varchar(15)", nullable=False)
    new = Field(name="phone", type="varchar(15)", nullable=True)
    changes = diff_field(old, new)
    assert any(c.severity == Severity.ADDITIVE for c in changes)


def test_field_nullable_tightened_is_breaking():
    """NOT NULL added → breaking (existing NULL rows fail)."""
    old = Field(name="phone", type="varchar(15)", nullable=True)
    new = Field(name="phone", type="varchar(15)", nullable=False)
    changes = diff_field(old, new)
    assert any(c.severity == Severity.BREAKING for c in changes)


def test_enum_value_added_is_additive():
    old = Field(name="s", type="enum", values=["a", "b"], nullable=False)
    new = Field(name="s", type="enum", values=["a", "b", "c"], nullable=False)
    changes = diff_field(old, new)
    assert all(c.severity == Severity.ADDITIVE for c in changes)
    assert any("`c`" in c.description for c in changes)


def test_enum_value_removed_is_breaking():
    old = Field(name="s", type="enum", values=["a", "b", "c"], nullable=False)
    new = Field(name="s", type="enum", values=["a", "b"], nullable=False)
    changes = diff_field(old, new)
    assert any(c.severity == Severity.BREAKING for c in changes)


def test_fk_reference_change_is_breaking():
    old = Field(name="user_id", type="int", nullable=False, references="users.user_id")
    new = Field(name="user_id", type="int", nullable=False, references="customers.id")
    changes = diff_field(old, new)
    assert any(c.severity == Severity.BREAKING for c in changes)


def test_pii_flag_set_is_warning():
    old = Field(name="email", type="varchar(255)", nullable=False, pii=False)
    new = Field(name="email", type="varchar(255)", nullable=False, pii=True)
    changes = diff_field(old, new)
    assert any(c.severity == Severity.WARNING for c in changes)


# ============================================================
# Contract-level diff
# ============================================================

def test_no_changes_when_identical():
    c1 = load_contract_from_string(BASE_YAML)
    c2 = load_contract_from_string(BASE_YAML)
    changes = diff_contracts(c1, c2)
    # Có thể có WARNING về version unchanged
    breaking = [c for c in changes if c.severity == Severity.BREAKING]
    assert breaking == []


def test_field_removed_is_breaking():
    """Xóa column → breaking."""
    import yaml
    old_data = yaml.safe_load(BASE_YAML)
    new_data = yaml.safe_load(BASE_YAML)
    new_data["metadata"]["version"] = "2.0.0"
    new_data["schema"]["fields"] = [f for f in new_data["schema"]["fields"] if f["name"] != "status"]

    old = load_contract_from_string(yaml.safe_dump(old_data))
    new = load_contract_from_string(yaml.safe_dump(new_data))
    changes = diff_contracts(old, new)
    assert any(c.severity == Severity.BREAKING and "status" in c.description and "REMOVED" in c.description
               for c in changes)


def test_nullable_field_added_is_additive():
    import yaml
    old_data = yaml.safe_load(BASE_YAML)
    new_data = yaml.safe_load(BASE_YAML)
    new_data["metadata"]["version"] = "1.1.0"
    new_data["schema"]["fields"].append(
        {"name": "discount", "type": "decimal(5,2)", "nullable": True}
    )
    old = load_contract_from_string(yaml.safe_dump(old_data))
    new = load_contract_from_string(yaml.safe_dump(new_data))
    changes = diff_contracts(old, new)
    breaking = [c for c in changes if c.severity == Severity.BREAKING]
    assert breaking == []
    assert any(c.severity == Severity.ADDITIVE for c in changes)


def test_required_field_added_is_breaking():
    """Thêm NOT NULL column → existing rows fail."""
    import yaml
    old_data = yaml.safe_load(BASE_YAML)
    new_data = yaml.safe_load(BASE_YAML)
    new_data["metadata"]["version"] = "2.0.0"
    new_data["schema"]["fields"].append(
        {"name": "mandatory_col", "type": "int", "nullable": False}
    )
    old = load_contract_from_string(yaml.safe_dump(old_data))
    new = load_contract_from_string(yaml.safe_dump(new_data))
    changes = diff_contracts(old, new)
    assert any(c.severity == Severity.BREAKING for c in changes)


def test_primary_key_change_is_breaking():
    import yaml
    old_data = yaml.safe_load(BASE_YAML)
    new_data = yaml.safe_load(BASE_YAML)
    new_data["metadata"]["version"] = "2.0.0"
    new_data["schema"]["primary_key"] = ["id", "amount"]  # composite
    old = load_contract_from_string(yaml.safe_dump(old_data))
    new = load_contract_from_string(yaml.safe_dump(new_data))
    changes = diff_contracts(old, new)
    assert any(c.severity == Severity.BREAKING and "primary_key" in c.category for c in changes)


def test_sla_tightening_is_warning():
    import yaml
    old_data = yaml.safe_load(BASE_YAML)
    old_data["sla"] = {"freshness_minutes": 10}
    new_data = yaml.safe_load(BASE_YAML)
    new_data["metadata"]["version"] = "1.1.0"
    new_data["sla"] = {"freshness_minutes": 5}
    old = load_contract_from_string(yaml.safe_dump(old_data))
    new = load_contract_from_string(yaml.safe_dump(new_data))
    changes = diff_contracts(old, new)
    assert any(c.severity == Severity.WARNING and "freshness tightened" in c.description
               for c in changes)
