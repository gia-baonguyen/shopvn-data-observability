"""
============================================================
Great Expectations Runner — Real GE programmatic API
============================================================
Script chạy 3 suites trên 3 bảng dùng GE library trực tiếp
(không cần `great_expectations init` CLI dance).

Mỗi suite được load từ JSON, validate trên bảng raw.<table>,
result lưu vào uncommitted/validations/.

Cách chạy:
    python runner.py
    python runner.py --suite raw_events_suite   # chỉ 1 suite

Exit code 0 = tất cả pass, 1 = có suite fail.
============================================================
"""

import argparse
import json
import os
import sys
from pathlib import Path

# Set GE home để không tự discover linh tinh
SCRIPT_DIR = Path(__file__).parent.absolute()
os.environ['GE_USAGE_STATS_OPT_OUT'] = '1'

import great_expectations as gx
from great_expectations.core.batch import RuntimeBatchRequest
from great_expectations.data_context import EphemeralDataContext
from great_expectations.data_context.types.base import (
    DataContextConfig,
    DatasourceConfig,
    InMemoryStoreBackendDefaults,
)


CONNECTION_STRING = "postgresql://postgres:postgres@postgres:5432/warehouse"

# Mapping: suite_name → (schema, table)
SUITE_TARGETS = {
    'stg_orders_suite': ('raw', 'raw_orders'),
    'stg_users_suite':  ('raw', 'raw_users'),
    'raw_events_suite': ('raw', 'raw_events'),
    # Auto-generated từ contracts (xem tools/contracts/generate_ge_suite.py)
    'orders_contract_suite':   ('raw', 'raw_orders'),
    'users_contract_suite':    ('raw', 'raw_users'),
    'products_contract_suite': ('raw', 'raw_products'),
}


def build_context() -> EphemeralDataContext:
    """Tạo DataContext in-memory với 1 PostgreSQL datasource."""
    config = DataContextConfig(
        datasources={
            "warehouse_postgres": DatasourceConfig(
                class_name="Datasource",
                execution_engine={
                    "class_name": "SqlAlchemyExecutionEngine",
                    "connection_string": CONNECTION_STRING,
                },
                data_connectors={
                    "runtime_data_connector": {
                        "class_name": "RuntimeDataConnector",
                        "batch_identifiers": ["default_identifier_name"],
                    },
                },
            )
        },
        store_backend_defaults=InMemoryStoreBackendDefaults(),
    )
    return EphemeralDataContext(project_config=config)


def load_suite_json(suite_name: str) -> dict:
    """Đọc file JSON suite."""
    path = SCRIPT_DIR / 'expectations' / f'{suite_name}.json'
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def run_suite(context: EphemeralDataContext, suite_name: str) -> dict:
    """Validate 1 suite trên target table tương ứng."""
    if suite_name not in SUITE_TARGETS:
        raise ValueError(f"Unknown suite: {suite_name}")
    schema, table = SUITE_TARGETS[suite_name]

    print(f"\n{'='*60}")
    print(f"  Running suite: {suite_name}")
    print(f"  Target: {schema}.{table}")
    print(f"{'='*60}")

    # Tạo suite trong context từ JSON
    suite_json = load_suite_json(suite_name)
    suite = context.add_or_update_expectation_suite(
        expectation_suite_name=suite_name,
    )
    for exp_config in suite_json['expectations']:
        suite.add_expectation(
            expectation_configuration=gx.core.ExpectationConfiguration(
                expectation_type=exp_config['expectation_type'],
                kwargs=exp_config['kwargs'],
                meta=exp_config.get('meta', {}),
            )
        )
    context.update_expectation_suite(suite)

    # Build batch request — query trực tiếp bảng
    batch_request = RuntimeBatchRequest(
        datasource_name="warehouse_postgres",
        data_connector_name="runtime_data_connector",
        data_asset_name=f"{schema}.{table}",
        runtime_parameters={
            "query": f"SELECT * FROM {schema}.{table}"
        },
        batch_identifiers={"default_identifier_name": "default"},
    )

    # Run validation
    validator = context.get_validator(
        batch_request=batch_request,
        expectation_suite_name=suite_name,
    )
    result = validator.validate()

    # Print summary
    stats = result.statistics
    success = result.success
    icon = "✅" if success else "❌"
    print(f"\n{icon} {suite_name}: {stats['successful_expectations']}/{stats['evaluated_expectations']} expectations passed")

    if not success:
        print("\n  Failed expectations:")
        for r in result.results:
            if not r.success:
                exp_type = r.expectation_config.expectation_type
                kwargs = r.expectation_config.kwargs
                col = kwargs.get('column', '(table)')
                observed = r.result.get('observed_value', 'N/A')
                print(f"    • [{col}] {exp_type}")
                print(f"      Expected: {kwargs}")
                print(f"      Observed: {observed}")

    return {
        "suite": suite_name,
        "success": success,
        "stats": stats,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--suite', help='Chỉ run 1 suite (default: tất cả)')
    args = parser.parse_args()

    context = build_context()

    suites_to_run = [args.suite] if args.suite else list(SUITE_TARGETS.keys())
    results = []
    for suite in suites_to_run:
        try:
            results.append(run_suite(context, suite))
        except Exception as e:
            print(f"\n❌ ERROR running {suite}: {e}")
            results.append({"suite": suite, "success": False, "error": str(e)})

    # Final summary
    print(f"\n{'='*60}")
    print("  FINAL SUMMARY")
    print(f"{'='*60}")
    all_passed = all(r['success'] for r in results)
    for r in results:
        icon = "✅" if r['success'] else "❌"
        print(f"  {icon} {r['suite']}")
    print(f"{'='*60}")

    sys.exit(0 if all_passed else 1)


if __name__ == '__main__':
    main()
