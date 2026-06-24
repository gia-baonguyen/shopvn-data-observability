"""
============================================================
Contract Loader — Parse YAML → ContractV1 dataclass
============================================================
Single source of truth — mọi tool khác (validate, diff, generate*)
chỉ làm việc với ContractV1 objects, không trực tiếp đọc YAML.
============================================================
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

try:
    from jsonschema import Draft202012Validator, ValidationError
    HAS_JSONSCHEMA = True
except ImportError:
    HAS_JSONSCHEMA = False
    ValidationError = Exception  # type: ignore


# ============================================================
# Dataclasses
# ============================================================

@dataclass
class Field:
    """1 column trong contract schema."""
    name: str
    type: str
    nullable: bool = True
    values: Optional[List[str]] = None       # bắt buộc nếu type == 'enum'
    references: Optional[str] = None         # "table.column"
    constraint: Optional[str] = None         # SQL expression
    description: Optional[str] = None
    pii: bool = False
    semantic: Optional[str] = None

    @property
    def is_enum(self) -> bool:
        return self.type == "enum"

    @property
    def base_type(self) -> str:
        """Parse 'decimal(12,2)' → 'decimal'. Hữu ích cho type comparison."""
        m = re.match(r"^(\w+)", self.type)
        return m.group(1) if m else self.type

    @property
    def type_params(self) -> List[int]:
        """'decimal(12,2)' → [12, 2]. '' nếu không có params."""
        m = re.search(r"\(([\d,\s]+)\)", self.type)
        if not m:
            return []
        return [int(x.strip()) for x in m.group(1).split(",")]


@dataclass
class Consumer:
    team: str
    purpose: str
    contact: Optional[str] = None


@dataclass
class BusinessRule:
    id: str
    description: str
    severity: str       # error | warn | info
    sql: Optional[str] = None


@dataclass
class SLA:
    freshness_minutes: Optional[int] = None
    completeness_pct: Optional[float] = None
    availability_pct: Optional[float] = None


@dataclass
class Producer:
    system: str         # mysql | postgres | kafka | api
    database: str
    table: str


@dataclass
class Metadata:
    name: str
    version: str        # semver
    owner: str
    description: Optional[str] = None
    tags: List[str] = field(default_factory=list)

    @property
    def version_tuple(self) -> tuple:
        return tuple(int(x) for x in self.version.split("."))


@dataclass
class BreakingChangePolicy:
    notice_period_days: int = 30
    requires_approval: List[str] = field(default_factory=list)


@dataclass
class ContractV1:
    """Contract V1 representation."""
    metadata: Metadata
    producer: Producer
    schema_fields: List[Field]
    primary_key: List[str]
    consumers: List[Consumer] = field(default_factory=list)
    business_rules: List[BusinessRule] = field(default_factory=list)
    sla: SLA = field(default_factory=SLA)
    retention: Dict[str, str] = field(default_factory=dict)
    breaking_changes: BreakingChangePolicy = field(default_factory=BreakingChangePolicy)

    # Source tracking (for diff, error messages)
    source_path: Optional[Path] = None
    raw_dict: Optional[Dict[str, Any]] = None

    # Convenience lookups
    def field_by_name(self, name: str) -> Optional[Field]:
        for f in self.schema_fields:
            if f.name == name:
                return f
        return None

    @property
    def field_names(self) -> List[str]:
        return [f.name for f in self.schema_fields]


# ============================================================
# Loader functions
# ============================================================

class ContractError(Exception):
    """Generic contract load/parse error."""
    pass


def load_contract(path) -> ContractV1:
    """Load contract YAML từ file path → ContractV1.

    Raises ContractError nếu file không tồn tại hoặc YAML invalid.
    KHÔNG validate semantic — chỉ load. Dùng validate.py để check.
    """
    path = Path(path)
    if not path.exists():
        raise ContractError(f"Contract file not found: {path}")
    if not path.is_file():
        raise ContractError(f"Not a file: {path}")

    try:
        with path.open(encoding="utf-8") as f:
            data = yaml.safe_load(f)
    except yaml.YAMLError as e:
        raise ContractError(f"YAML parse error in {path}: {e}")

    if not isinstance(data, dict):
        raise ContractError(f"Contract root must be dict, got {type(data)}")

    contract = parse_dict(data)
    contract.source_path = path
    contract.raw_dict = data
    return contract


def load_contract_from_string(text: str) -> ContractV1:
    """Hữu ích cho test + git show (parse 1 version từ string)."""
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as e:
        raise ContractError(f"YAML parse error: {e}")
    if not isinstance(data, dict):
        raise ContractError(f"Contract root must be dict")
    contract = parse_dict(data)
    contract.raw_dict = data
    return contract


def parse_dict(data: Dict[str, Any]) -> ContractV1:
    """Convert dict (đã parse từ YAML) → ContractV1.

    Missing required fields → ContractError (clear message).
    Dùng validate.py để check JSON schema chi tiết hơn.
    """
    try:
        return _parse_dict_strict(data)
    except KeyError as e:
        raise ContractError(f"Missing required field: {e}") from e


def _parse_dict_strict(data: Dict[str, Any]) -> ContractV1:
    md = data["metadata"]
    metadata = Metadata(
        name=md["name"],
        version=md["version"],
        owner=md["owner"],
        description=md.get("description"),
        tags=list(md.get("tags") or []),
    )

    pd = data["producer"]
    producer = Producer(system=pd["system"], database=pd["database"], table=pd["table"])

    sc = data["schema"]
    fields_list = [
        Field(
            name=f["name"],
            type=f["type"],
            nullable=f.get("nullable", True),
            values=list(f.get("values") or []) or None,
            references=f.get("references"),
            constraint=f.get("constraint"),
            description=f.get("description"),
            pii=f.get("pii", False),
            semantic=f.get("semantic"),
        )
        for f in sc["fields"]
    ]

    consumers = [
        Consumer(team=c["team"], purpose=c["purpose"], contact=c.get("contact"))
        for c in data.get("consumers", [])
    ]

    business_rules = [
        BusinessRule(
            id=br["id"], description=br["description"],
            severity=br["severity"], sql=br.get("sql"),
        )
        for br in data.get("business_rules", [])
    ]

    sla_dict = data.get("sla", {}) or {}
    sla = SLA(
        freshness_minutes=sla_dict.get("freshness_minutes"),
        completeness_pct=sla_dict.get("completeness_pct"),
        availability_pct=sla_dict.get("availability_pct"),
    )

    bc_dict = data.get("breaking_changes", {}) or {}
    breaking = BreakingChangePolicy(
        notice_period_days=bc_dict.get("notice_period_days", 30),
        requires_approval=list(bc_dict.get("requires_approval") or []),
    )

    return ContractV1(
        metadata=metadata,
        producer=producer,
        primary_key=list(sc["primary_key"]),
        schema_fields=fields_list,
        consumers=consumers,
        business_rules=business_rules,
        sla=sla,
        retention=dict(data.get("retention", {}) or {}),
        breaking_changes=breaking,
    )


# ============================================================
# JSON Schema validation
# ============================================================

def load_json_schema(schema_path: Optional[Path] = None) -> Dict[str, Any]:
    """Load contract.schema.json. Default: contracts/_schema/contract.schema.json."""
    if schema_path is None:
        # Relative to this file's parent's parent (project root)
        schema_path = Path(__file__).resolve().parent.parent.parent / \
            "contracts" / "_schema" / "contract.schema.json"
    with schema_path.open(encoding="utf-8") as f:
        return json.load(f)


def validate_against_json_schema(
    contract_dict: Dict[str, Any],
    schema: Optional[Dict[str, Any]] = None,
) -> List[str]:
    """Validate YAML dict vs JSON Schema. Trả về list lỗi (rỗng = OK)."""
    if not HAS_JSONSCHEMA:
        return ["jsonschema library không cài đặt — `pip install jsonschema`"]

    if schema is None:
        schema = load_json_schema()

    validator = Draft202012Validator(schema)
    errors = sorted(validator.iter_errors(contract_dict), key=lambda e: e.path)
    if not errors:
        return []

    msgs = []
    for err in errors:
        path = ".".join(str(p) for p in err.absolute_path) or "<root>"
        msgs.append(f"[{path}] {err.message}")
    return msgs


# ============================================================
# Helpers
# ============================================================

def find_all_contracts(contracts_dir = "contracts") -> List[Path]:
    """Tìm tất cả contract YAML files trong directory."""
    p = Path(contracts_dir)
    if not p.exists():
        return []
    return sorted(p.glob("*.contract.yml")) + sorted(p.glob("*.contract.yaml"))


def load_all_contracts(contracts_dir = "contracts") -> List[ContractV1]:
    """Load tất cả contracts trong directory."""
    return [load_contract(f) for f in find_all_contracts(contracts_dir)]


if __name__ == "__main__":
    # Smoke test
    import sys
    if len(sys.argv) < 2:
        print("Usage: python -m tools.contracts.loader <contract.yml>")
        sys.exit(1)
    c = load_contract(sys.argv[1])
    print(f"Loaded contract: {c.metadata.name} v{c.metadata.version}")
    print(f"  Owner: {c.metadata.owner}")
    print(f"  Producer: {c.producer.system}://{c.producer.database}.{c.producer.table}")
    print(f"  Fields ({len(c.schema_fields)}):")
    for f in c.schema_fields:
        nullable = "?" if f.nullable else "!"
        enum = f" {{{','.join(f.values)}}}" if f.is_enum else ""
        print(f"    {nullable} {f.name}: {f.type}{enum}")
    print(f"  Consumers: {[c.team for c in c.consumers]}")
    print(f"  SLA: freshness={c.sla.freshness_minutes}m, "
          f"completeness={c.sla.completeness_pct}%")
