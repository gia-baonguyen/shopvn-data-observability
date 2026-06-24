"""
Tests cho tools.contracts.loader

Run: python -m pytest tools/contracts/tests/test_loader.py -v
"""

import pytest
from pathlib import Path
from tools.contracts.loader import (
    ContractError,
    Field,
    load_contract,
    load_contract_from_string,
    validate_against_json_schema,
    load_json_schema,
    parse_dict,
)


# ============================================================
# Fixtures
# ============================================================

MINIMAL_CONTRACT_YAML = """
apiVersion: shopvn/v1
kind: DataContract
metadata:
  name: foo
  version: 1.0.0
  owner: test-team
producer:
  system: mysql
  database: testdb
  table: foo
schema:
  primary_key: [id]
  fields:
    - {name: id, type: int, nullable: false}
"""

FULL_CONTRACT_YAML = """
apiVersion: shopvn/v1
kind: DataContract
metadata:
  name: orders
  version: 1.2.3
  owner: backend-team
  description: Test orders contract
  tags: [oltp, test]
producer:
  system: mysql
  database: shopvn_app
  table: orders
consumers:
  - team: data-team
    purpose: analytics
    contact: data@test.local
schema:
  primary_key: [order_id]
  fields:
    - {name: order_id, type: int, nullable: false}
    - {name: amount, type: "decimal(12,2)", nullable: false, constraint: "> 0"}
    - {name: status, type: enum, nullable: false, values: [a, b, c]}
business_rules:
  - {id: br_001, description: test rule, severity: error}
sla:
  freshness_minutes: 5
  completeness_pct: 99.9
retention:
  oltp: indefinite
  kafka: "7d"
breaking_changes:
  notice_period_days: 30
  requires_approval: [lead-x, lead-y]
"""


# ============================================================
# Test parse_dict / load_contract_from_string
# ============================================================

def test_load_minimal_contract():
    """Contract tối thiểu (chỉ required fields) phải load thành công."""
    c = load_contract_from_string(MINIMAL_CONTRACT_YAML)
    assert c.metadata.name == "foo"
    assert c.metadata.version == "1.0.0"
    assert c.metadata.owner == "test-team"
    assert c.producer.system == "mysql"
    assert c.producer.table == "foo"
    assert c.primary_key == ["id"]
    assert len(c.schema_fields) == 1
    assert c.schema_fields[0].name == "id"
    assert c.schema_fields[0].nullable is False


def test_load_full_contract():
    """Contract với mọi field optional phải load đúng."""
    c = load_contract_from_string(FULL_CONTRACT_YAML)
    assert c.metadata.tags == ["oltp", "test"]
    assert len(c.consumers) == 1
    assert c.consumers[0].team == "data-team"
    assert c.consumers[0].contact == "data@test.local"
    assert len(c.business_rules) == 1
    assert c.business_rules[0].id == "br_001"
    assert c.sla.freshness_minutes == 5
    assert c.sla.completeness_pct == 99.9
    assert c.retention["kafka"] == "7d"
    assert c.breaking_changes.notice_period_days == 30
    assert "lead-x" in c.breaking_changes.requires_approval


def test_enum_field_parsing():
    """Enum field phải có values list."""
    c = load_contract_from_string(FULL_CONTRACT_YAML)
    status_field = c.field_by_name("status")
    assert status_field is not None
    assert status_field.is_enum
    assert status_field.values == ["a", "b", "c"]


def test_decimal_field_params():
    """decimal(12,2) phải parse base_type='decimal', type_params=[12, 2]."""
    c = load_contract_from_string(FULL_CONTRACT_YAML)
    amount = c.field_by_name("amount")
    assert amount.base_type == "decimal"
    assert amount.type_params == [12, 2]


def test_field_by_name():
    c = load_contract_from_string(FULL_CONTRACT_YAML)
    assert c.field_by_name("order_id") is not None
    assert c.field_by_name("not_exist") is None


def test_field_names():
    c = load_contract_from_string(FULL_CONTRACT_YAML)
    assert c.field_names == ["order_id", "amount", "status"]


# ============================================================
# Test version parsing
# ============================================================

def test_version_tuple():
    c = load_contract_from_string(FULL_CONTRACT_YAML)
    assert c.metadata.version_tuple == (1, 2, 3)


# ============================================================
# Test load_contract from file
# ============================================================

def test_load_real_contract_files():
    """Load các contract thật trong project."""
    project_root = Path(__file__).resolve().parents[3]
    contracts_dir = project_root / "contracts"
    for path in contracts_dir.glob("*.contract.yml"):
        c = load_contract(path)
        assert c.metadata.name
        assert c.metadata.version
        assert c.schema_fields  # Non-empty


def test_load_nonexistent_raises():
    with pytest.raises(ContractError, match="not found"):
        load_contract("nonexistent_file.yml")


def test_load_invalid_yaml_raises():
    bad_yaml = "this: is: not: valid: yaml"
    with pytest.raises(ContractError, match="YAML parse"):
        load_contract_from_string(bad_yaml)


def test_load_non_dict_root_raises():
    with pytest.raises(ContractError, match="must be dict"):
        load_contract_from_string("- just a list")


# ============================================================
# Test JSON Schema validation
# ============================================================

def test_minimal_contract_passes_jsonschema():
    """Contract tối thiểu phải pass JSON Schema validation."""
    import yaml as _yaml
    data = _yaml.safe_load(MINIMAL_CONTRACT_YAML)
    schema = load_json_schema()
    errors = validate_against_json_schema(data, schema)
    assert errors == [], f"Unexpected errors: {errors}"


def test_full_contract_passes_jsonschema():
    import yaml as _yaml
    data = _yaml.safe_load(FULL_CONTRACT_YAML)
    schema = load_json_schema()
    errors = validate_against_json_schema(data, schema)
    assert errors == [], f"Errors: {errors}"


def test_missing_required_field_fails():
    """Contract thiếu 'metadata' phải fail JSON Schema."""
    import yaml as _yaml
    bad = _yaml.safe_load(MINIMAL_CONTRACT_YAML)
    del bad["metadata"]
    errors = validate_against_json_schema(bad)
    assert any("metadata" in e for e in errors)


def test_invalid_apiversion_fails():
    import yaml as _yaml
    bad = _yaml.safe_load(MINIMAL_CONTRACT_YAML)
    bad["apiVersion"] = "wrong/version"
    errors = validate_against_json_schema(bad)
    assert len(errors) > 0


def test_invalid_version_format_fails():
    """Version phải là MAJOR.MINOR.PATCH."""
    import yaml as _yaml
    bad = _yaml.safe_load(MINIMAL_CONTRACT_YAML)
    bad["metadata"]["version"] = "1.0"  # Missing patch
    errors = validate_against_json_schema(bad)
    assert any("version" in e for e in errors)


def test_field_name_must_be_snake_case():
    """Field name pattern enforce snake_case."""
    import yaml as _yaml
    bad = _yaml.safe_load(MINIMAL_CONTRACT_YAML)
    bad["schema"]["fields"][0]["name"] = "OrderID"  # CamelCase
    errors = validate_against_json_schema(bad)
    assert any("name" in e for e in errors)
