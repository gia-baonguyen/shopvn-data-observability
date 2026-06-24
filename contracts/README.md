# ShopVN Data Contracts

> Single source of truth cho mọi data entity. 1 file YAML = Avro + dbt sources + GE expectations.

## Quick start

```bash
# Validate tất cả contracts
make contracts-validate

# So sánh contract hiện tại với git HEAD (check breaking changes)
python -m tools.contracts.diff contracts/orders.contract.yml

# Generate Avro + dbt sources + GE từ contracts
make contracts-generate

# Publish (đăng ký Avro tới Schema Registry)
make contracts-publish

# Mở Contract Registry UI
make contracts-ui     # http://localhost:8089
```

## Format

Mỗi contract = 1 file YAML trong folder `contracts/` (đặt tên `<entity>.contract.yml`).

Cấu trúc tóm tắt:
```yaml
apiVersion: shopvn/v1
kind: DataContract
metadata: {name, version, owner, description, tags}
producer: {system, database, table}        # MySQL OLTP
consumers: [{team, purpose, contact}, ...]
schema:
  primary_key: [...]
  fields: [{name, type, nullable, values?, references?, constraint?, pii?}, ...]
business_rules: [{id, description, severity}, ...]
sla: {freshness_minutes, completeness_pct, availability_pct}
retention: {oltp, kafka, warehouse_raw, warehouse_marts}
breaking_changes: {notice_period_days, requires_approval}
```

Full JSON Schema: [_schema/contract.schema.json](_schema/contract.schema.json).

## Field types

| Contract type | MySQL type tương ứng | Avro type |
|---------------|---------------------|-----------|
| `int`         | INT, BIGINT, ... | `int` |
| `bigint`      | BIGINT | `long` |
| `decimal(P,S)` | DECIMAL(P,S) | `bytes` + logicalType=decimal |
| `varchar(N)`  | VARCHAR(N) | `string` |
| `text`        | TEXT/LONGTEXT | `string` |
| `timestamp`   | TIMESTAMP/DATETIME | `long` + logicalType=timestamp-micros |
| `date`        | DATE | `int` + logicalType=date |
| `boolean`     | BOOLEAN/TINYINT(1) | `boolean` |
| `enum`        | VARCHAR + CHECK | `enum` |
| `json`        | JSON | `string` |

## Workflow đổi contract

```
┌────────────────────┐
│ 1. Edit YAML file  │  vd: thêm column mới
└──────────┬─────────┘
           ↓
┌────────────────────┐
│ 2. Bump version    │  metadata.version bump (semver)
└──────────┬─────────┘
           ↓
┌────────────────────┐
│ 3. Run diff local  │  python -m tools.contracts.diff contracts/X.yml
└──────────┬─────────┘
           ↓ commit + push
┌────────────────────┐
│ 4. GitHub Action   │  CI validate + diff + check breaking
│    contracts-ci    │  Auto-comment trên PR
└──────────┬─────────┘
           ↓
┌────────────────────┐
│ 5. Review + Merge  │  Cần approval nếu breaking change
└──────────┬─────────┘
           ↓
┌────────────────────┐
│ 6. Publish          │  Avro register, dbt sources regen,
│    (post-merge)     │  GE suite regen, Telegram notify
└─────────────────────┘
```

## Severity của changes (diff output)

| Severity | Examples | Action |
|----------|----------|--------|
| **BREAKING** | Remove column, narrow type, remove enum value, add NOT NULL column | Block merge, require approval |
| **WARNING** | Tighten SLA, change owner, add consumer team | Review carefully |
| **ADDITIVE** | Add nullable column, widen type, add enum value | Auto-merge if CI green |

## Files trong folder này

```
contracts/
├── README.md                          # File này
├── _schema/
│   └── contract.schema.json           # JSON Schema validate contracts
├── orders.contract.yml                # Orders entity contract
├── users.contract.yml                 # Users entity contract
├── products.contract.yml              # Products entity contract
└── _generated/                        # AUTO-GENERATED (gitignored)
    ├── orders.avsc                    # Avro schema
    ├── users.avsc
    ├── products.avsc
    └── sources_generated.yml          # dbt sources block
```

> ⚠️ **KHÔNG sửa** files trong `_generated/` — chúng được regenerate mỗi lần `make contracts-generate`.

## DO / DON'T

✅ **DO**:
- Bump `metadata.version` mỗi khi thay đổi
- Thêm `description` cho mọi field mới
- Mark PII fields với `pii: true` (compliance!)
- Báo trước `notice_period_days` trước breaking change
- Approve PR breaking change với team-lead listed trong `requires_approval`

❌ **DON'T**:
- KHÔNG sửa contract mà không bump version
- KHÔNG xóa field → soft-deprecate trước (add `deprecated: true` tag)
- KHÔNG hardcode constants trong code → import từ contract YAML
- KHÔNG sửa `_generated/` trực tiếp
- KHÔNG bypass CI để merge breaking changes

## Cross-references

- Schema Registry URL: http://localhost:8081/subjects
- dbt sources được generate từ contracts: [dbt/models/staging/sources.yml](../dbt/models/staging/sources.yml)
- GE suites được generate: [great_expectations/expectations/](../great_expectations/expectations/)
- Airflow DAG validate: [airflow/dags/etl_daily_orders.py](../airflow/dags/etl_daily_orders.py) task `validate_contracts`
- SLA enforcement: [airflow/dags/contracts_sla_check.py](../airflow/dags/contracts_sla_check.py)

## FAQ

**Q: Có thể có nhiều version của 1 contract cùng lúc không?**
A: Không, chỉ 1 version active tại 1 thời điểm (latest in git). Schema Registry track all historical versions.

**Q: Backend đổi MySQL schema mà không update contract thì sao?**
A: `validate_contracts` task trong Airflow DAG sẽ FAIL khi cross-check với MySQL → Telegram alert → require fix.

**Q: Nếu CI down có thể merge bypass không?**
A: Có thể (admin), nhưng `validate_contracts` runtime check sẽ catch ở DAG run đầu tiên sau merge.
