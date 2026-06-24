"""
ShopVN Data Contracts toolkit.

Modules:
- loader: Parse contract YAML → ContractV1 dataclass
- validate: CLI validate contracts vs JSON schema + MySQL + Schema Registry
- diff: CLI so sánh 2 versions, classify breaking/non-breaking changes
- generate_avro: Contract → Avro schema (Schema Registry publish)
- generate_dbt_sources: Contract → dbt sources.yml block
- generate_ge_suite: Contract → Great Expectations JSON suite
- publish: Orchestrator chạy tất cả generators + publish
"""

__version__ = "1.0.0"
