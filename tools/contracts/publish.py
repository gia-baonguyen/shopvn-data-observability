"""
============================================================
Publish orchestrator — chạy cả 3 generators + register Schema Registry
============================================================
1. Generate Avro files (.avsc) → contracts/_generated/
2. Register Avro lên Schema Registry (port 8081)
3. Generate dbt sources.yml (replace dbt/models/staging/sources.yml)
4. Generate GE suites JSON (replace great_expectations/expectations/*_contract_suite.json)
5. (Optional) Telegram notify khi publish thành công

Cách chạy:
    python -m tools.contracts.publish
    python -m tools.contracts.publish --skip-registry
    python -m tools.contracts.publish --notify-telegram
============================================================
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

from .generate_avro import generate_avro_schema, publish_to_registry, write_avro_file
from .generate_dbt_sources import write_sources_yml
from .generate_ge_suite import build_expectations, write_suite
from .loader import find_all_contracts, load_contract


def notify_telegram(message: str, bridge_url: str = "http://localhost:8088") -> bool:
    """POST tới telegram-bridge /custom. Returns True nếu success."""
    try:
        payload = json.dumps({"text": message}).encode("utf-8")
        req = urllib.request.Request(
            f"{bridge_url.rstrip('/')}/custom",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        resp = urllib.request.urlopen(req, timeout=5)
        return resp.status == 200
    except Exception:
        return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contracts-dir", default="contracts")
    parser.add_argument("--skip-registry", action="store_true")
    parser.add_argument("--skip-dbt", action="store_true")
    parser.add_argument("--skip-ge", action="store_true")
    parser.add_argument("--registry-url",
                        default=os.getenv("SCHEMA_REGISTRY_URL", "http://localhost:8081"))
    parser.add_argument("--notify-telegram", action="store_true")
    parser.add_argument("--telegram-bridge",
                        default=os.getenv("TELEGRAM_BRIDGE_URL", "http://localhost:8088"))
    args = parser.parse_args()

    paths = find_all_contracts(args.contracts_dir)
    if not paths:
        print(f"❌ Không tìm thấy contracts trong {args.contracts_dir}/")
        sys.exit(1)

    contracts = [load_contract(p) for p in paths]
    print(f"📋 Loaded {len(contracts)} contracts: {[c.metadata.name for c in contracts]}")

    contracts_dir = Path(args.contracts_dir)
    generated_dir = contracts_dir / "_generated"

    # ========================================================
    # Step 1: Generate Avro .avsc files
    # ========================================================
    print(f"\n🔧 Step 1: Generate Avro schemas")
    avsc_paths = []
    for c in contracts:
        avsc_path = write_avro_file(c, generated_dir)
        avsc_paths.append((c, avsc_path))
        print(f"  ✓ {avsc_path}")

    # ========================================================
    # Step 2: Register to Schema Registry
    # ========================================================
    sr_results = []
    if not args.skip_registry:
        print(f"\n📤 Step 2: Register to Schema Registry ({args.registry_url})")
        for c, _ in avsc_paths:
            resp = publish_to_registry(
                generate_avro_schema(c), c, args.registry_url
            )
            if "error" in resp:
                print(f"  ⚠ {c.metadata.name}: {resp['error']} — {resp.get('body', '')[:120]}")
            else:
                print(f"  ✓ shopvn.{c.producer.table}-value → id={resp.get('id')}")
                sr_results.append((c.metadata.name, resp.get("id")))
    else:
        print(f"\n⏭ Step 2: Skipped (--skip-registry)")

    # ========================================================
    # Step 3: dbt sources.yml
    # ========================================================
    if not args.skip_dbt:
        print(f"\n🔧 Step 3: Generate dbt sources.yml")
        dbt_sources_path = Path("dbt/models/staging/sources.yml")
        write_sources_yml(contracts, dbt_sources_path)
        print(f"  ✓ {dbt_sources_path}")
    else:
        print(f"\n⏭ Step 3: Skipped (--skip-dbt)")

    # ========================================================
    # Step 4: GE suites
    # ========================================================
    if not args.skip_ge:
        print(f"\n🔧 Step 4: Generate Great Expectations suites")
        ge_dir = Path("great_expectations/expectations")
        for c in contracts:
            out = write_suite(c, ge_dir)
            n = len(build_expectations(c))
            print(f"  ✓ {out.name} ({n} expectations)")
    else:
        print(f"\n⏭ Step 4: Skipped (--skip-ge)")

    # ========================================================
    # Step 5: Telegram notify (optional)
    # ========================================================
    if args.notify_telegram:
        print(f"\n📣 Step 5: Notify Telegram")
        details = "\n".join(
            f"- {c.metadata.name} v{c.metadata.version}" for c in contracts
        )
        msg = (
            f"<b>📋 Data Contracts published</b>\n\n"
            f"{len(contracts)} contracts:\n{details}\n\n"
            f"Schema Registry: {len(sr_results)} subjects registered"
        )
        if notify_telegram(msg, args.telegram_bridge):
            print(f"  ✓ Telegram message sent")
        else:
            print(f"  ⚠ Telegram failed (bridge unreachable?)")

    print(f"\n✅ Publish complete!")


if __name__ == "__main__":
    main()
