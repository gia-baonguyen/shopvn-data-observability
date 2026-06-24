"""
Tests cho tools.contracts.validate — không cần MySQL/SR connectivity.

Run: python -m pytest tools/contracts/tests/test_validate.py -v
"""

import pytest
from tools.contracts.validate import (
    types_compatible,
    check_yaml_schema,
    validate_one,
)
from tools.contracts.loader import load_contract_from_string


# ============================================================
# types_compatible
# ============================================================

def test_int_compatible_with_mysql_int():
    assert types_compatible("int", "int") is True
    assert types_compatible("int", "integer") is True
    assert types_compatible("int", "bigint") is True


def test_varchar_compatible_with_mysql_varchar():
    assert types_compatible("varchar(255)", "varchar") is True
    assert types_compatible("varchar(50)", "char") is True


def test_decimal_compatible_with_mysql_decimal():
    assert types_compatible("decimal(12,2)", "decimal") is True
    assert types_compatible("decimal(12,2)", "numeric") is True


def test_enum_compatible_with_varchar():
    """Project dùng VARCHAR + CHECK cho enum."""
    assert types_compatible("enum", "varchar") is True


def test_timestamp_compatible():
    assert types_compatible("timestamp", "timestamp") is True
    assert types_compatible("timestamp", "datetime") is True


def test_incompatible_types():
    assert types_compatible("int", "varchar") is False
    assert types_compatible("decimal", "varchar") is False


# ============================================================
# check_yaml_schema
# ============================================================

VALID_YAML = """
apiVersion: shopvn/v1
kind: DataContract
metadata:
  name: test
  version: 1.0.0
  owner: test-team
producer:
  system: mysql
  database: db
  table: test
schema:
  primary_key: [id]
  fields:
    - {name: id, type: int, nullable: false}
"""


def test_check_yaml_schema_valid():
    c = load_contract_from_string(VALID_YAML)
    errors = check_yaml_schema(c)
    assert errors == []


def test_check_yaml_schema_invalid_kind():
    bad = VALID_YAML.replace("DataContract", "SomethingElse")
    c = load_contract_from_string(bad)
    errors = check_yaml_schema(c)
    assert any("kind" in e for e in errors)


# ============================================================
# validate_one (without MySQL)
# ============================================================

def test_validate_one_skip_mysql(tmp_path):
    """Skip MySQL check phải pass với chỉ YAML schema."""
    contract_file = tmp_path / "test.contract.yml"
    contract_file.write_text(VALID_YAML, encoding="utf-8")

    mysql_cfg = {"host": "localhost", "port": 3306, "user": "x", "password": "x"}
    ok, msgs = validate_one(contract_file, mysql_cfg, registry_url=None, skip_mysql=True)
    assert ok is True
    assert msgs == []


def test_validate_one_with_bad_yaml(tmp_path):
    bad_yaml = """
apiVersion: shopvn/v2
kind: NotAContract
metadata:
  name: BadName
"""
    contract_file = tmp_path / "bad.contract.yml"
    contract_file.write_text(bad_yaml, encoding="utf-8")

    mysql_cfg = {"host": "localhost", "port": 3306, "user": "x", "password": "x"}
    ok, msgs = validate_one(contract_file, mysql_cfg, registry_url=None, skip_mysql=True)
    assert ok is False
    assert len(msgs) > 0


def test_validate_real_contracts_yaml_only(tmp_path):
    """Tất cả 3 contracts thật phải pass YAML schema validation."""
    from pathlib import Path
    project_root = Path(__file__).resolve().parents[3]
    contracts_dir = project_root / "contracts"
    mysql_cfg = {"host": "localhost", "port": 3306, "user": "x", "password": "x"}

    for contract_path in contracts_dir.glob("*.contract.yml"):
        ok, msgs = validate_one(
            contract_path, mysql_cfg,
            registry_url=None, skip_mysql=True
        )
        # Filter ra chỉ errors (không phải warnings)
        errors = [m for m in msgs if "WARN" not in m]
        assert errors == [], (
            f"Contract {contract_path.name} failed validation:\n"
            + "\n".join(errors)
        )
