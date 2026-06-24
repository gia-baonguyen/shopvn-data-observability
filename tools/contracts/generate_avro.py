"""
============================================================
Generate Avro schema từ contract YAML
============================================================
- Convert ContractV1 → Avro schema dict
- Write file `.avsc` ra contracts/_generated/
- (Optional) Register lên Confluent Schema Registry

Cách chạy:
    python -m tools.contracts.generate_avro contracts/orders.contract.yml
    python -m tools.contracts.generate_avro --all
    python -m tools.contracts.generate_avro --all --publish    # đăng ký SR
============================================================
"""

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from .loader import ContractV1, Field, find_all_contracts, load_contract


# ============================================================
# Type mapping: Contract type → Avro type
# ============================================================

def contract_type_to_avro(field: Field, contract_name: str) -> Union[Dict[str, Any], str]:
    """Convert 1 contract Field → Avro type definition.

    Returns:
        Avro type spec — có thể là string (primitive) hoặc dict (complex).
        KHÔNG wrap với null union — caller xử lý nullable.
    """
    t = field.type
    base = field.base_type.lower()

    # Enum
    if base == "enum":
        if not field.values:
            raise ValueError(f"Enum field `{field.name}` thiếu values")
        # Avro enum names phải PascalCase + match contract
        enum_name = "".join(w.capitalize() for w in field.name.split("_"))
        return {
            "type": "enum",
            "name": f"{contract_name.capitalize()}{enum_name}Enum",
            "symbols": list(field.values),
        }

    # Decimal
    if base == "decimal":
        params = field.type_params
        precision = params[0] if len(params) > 0 else 12
        scale = params[1] if len(params) > 1 else 2
        return {
            "type": "bytes",
            "logicalType": "decimal",
            "precision": precision,
            "scale": scale,
        }

    # Timestamp
    if base in ("timestamp", "datetime"):
        return {"type": "long", "logicalType": "timestamp-micros"}

    if base == "date":
        return {"type": "int", "logicalType": "date"}

    # Numeric
    if base == "tinyint" or base == "smallint":
        return "int"
    if base == "int" or base == "integer" or base == "mediumint":
        return "int"
    if base == "bigint":
        return "long"

    # String
    if base in ("varchar", "char", "text", "longtext", "mediumtext"):
        return "string"

    # Boolean
    if base in ("boolean", "bool"):
        return "boolean"

    # JSON
    if base == "json":
        return "string"  # store as serialized

    # Fallback
    return "string"


# ============================================================
# Generate Avro schema dict
# ============================================================

def generate_avro_schema(contract: ContractV1) -> Dict[str, Any]:
    """Convert ContractV1 → Avro schema dict (ready to serialize)."""
    fields = []
    for f in contract.schema_fields:
        avro_type = contract_type_to_avro(f, contract.metadata.name)

        # Wrap null union nếu nullable
        if f.nullable:
            if isinstance(avro_type, str):
                type_spec: Any = ["null", avro_type]
            else:
                type_spec = ["null", avro_type]
            default = None
            field_def: Dict[str, Any] = {
                "name": f.name,
                "type": type_spec,
                "default": default,
            }
        else:
            field_def = {"name": f.name, "type": avro_type}

        if f.description:
            field_def["doc"] = f.description

        fields.append(field_def)

    return {
        "type": "record",
        "name": f"{contract.metadata.name.capitalize()}Record",
        "namespace": f"vn.shopvn.{contract.producer.database}",
        "doc": contract.metadata.description or f"Auto-generated from contract v{contract.metadata.version}",
        "fields": fields,
    }


# ============================================================
# Schema Registry publish
# ============================================================

def publish_to_registry(
    avro_schema: Dict[str, Any],
    contract: ContractV1,
    registry_url: str = "http://localhost:8081",
) -> Dict[str, Any]:
    """Đăng ký Avro schema tới Confluent Schema Registry.

    Returns response dict (có {id} nếu thành công).
    """
    subject = f"shopvn.{contract.producer.table}-value"
    schema_str = json.dumps(avro_schema)
    payload = json.dumps({"schema": schema_str}).encode("utf-8")

    url = f"{registry_url.rstrip('/')}/subjects/{subject}/versions"
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/vnd.schemaregistry.v1+json"},
        method="POST",
    )
    try:
        resp = urllib.request.urlopen(req, timeout=10)
        return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        return {"error": f"HTTP {e.code}", "body": body, "subject": subject}


# ============================================================
# CLI
# ============================================================

def write_avro_file(contract: ContractV1, output_dir: Path) -> Path:
    """Write Avro .avsc file. Returns path."""
    output_dir.mkdir(parents=True, exist_ok=True)
    schema = generate_avro_schema(contract)
    output_path = output_dir / f"{contract.metadata.name}.avsc"
    with output_path.open("w", encoding="utf-8") as f:
        json.dump(schema, f, indent=2)
    return output_path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("contracts", nargs="*")
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--contracts-dir", default="contracts")
    parser.add_argument("--output-dir", default="contracts/_generated")
    parser.add_argument("--publish", action="store_true",
                        help="Đăng ký lên Schema Registry")
    parser.add_argument("--registry-url", default="http://localhost:8081")
    args = parser.parse_args()

    if args.all or not args.contracts:
        paths = find_all_contracts(args.contracts_dir)
    else:
        paths = [Path(p) for p in args.contracts]

    output_dir = Path(args.output_dir)
    success = 0
    fail = 0

    for path in paths:
        print(f"\n=== {path.name} ===")
        try:
            contract = load_contract(path)
            avsc_path = write_avro_file(contract, output_dir)
            print(f"  ✓ Generated: {avsc_path}")

            if args.publish:
                resp = publish_to_registry(
                    generate_avro_schema(contract),
                    contract,
                    args.registry_url,
                )
                if "error" in resp:
                    print(f"  ✗ Publish failed: {resp['error']}")
                    print(f"    {resp.get('body', '')[:200]}")
                    fail += 1
                    continue
                print(f"  ✓ Registered subject `shopvn.{contract.producer.table}-value` "
                      f"id={resp.get('id')}")
            success += 1
        except Exception as e:
            print(f"  ✗ Error: {e}")
            fail += 1

    print(f"\n=== Summary: {success} OK, {fail} FAIL ===")
    sys.exit(0 if fail == 0 else 1)


if __name__ == "__main__":
    main()
