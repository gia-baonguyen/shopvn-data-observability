# Data Governance Stack — Luồng hoạt động chi tiết

Tài liệu này giải thích end-to-end Data Governance Stack của ShopVN (6 layers,
4 services Docker, ~15 files). Dùng để:
- **Onboard người mới** hiểu architecture trong 15 phút
- **Debug** khi compliance score giảm hoặc GDPR cascade fail
- **Demo cho interviewer** với sequence diagram + code path trace
- **Mở rộng** thêm entity / policy / role mới

Stack này build trên top của **Data Contracts Platform** đã có
([services/dataops_bot/FLOW.md](../services/dataops_bot/FLOW.md) là 1 tài liệu
tương tự cho component khác).

## 1. Kiến trúc tổng quát

```
┌─────────────────────────────────────────────────────────────────────────┐
│                     CONTROL PLANE — CLI + UI                            │
│                                                                         │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌─────────────┐ │
│  │ scanner CLI  │  │ views gen    │  │ policy check │  │ compliance  │ │
│  │ detect_pii.py│  │ _masked_     │  │ check_       │  │ UI :8093    │ │
│  │              │  │  views.py    │  │ policies.py  │  │ (FastAPI)   │ │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘  └──────┬──────┘ │
│         │ Layer A         │ Layer C         │ Layer E         │ Layer F│
└─────────┼─────────────────┼─────────────────┼─────────────────┼────────┘
          │                 │                 │                 │
          │ writes          │ generates SQL   │ writes          │ reads
          ▼                 ▼                 ▼                 ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                  STORAGE — PostgreSQL `audit` schema                    │
│                                                                         │
│  audit.access_log              audit.pii_columns_registry               │
│  audit.gdpr_log                audit.policy_violations                  │
│                                                                         │
│         ▲                                                               │
│         │ INSERT (auto)                                                 │
│         │                                                               │
│  ┌──────┴────────────────────┐    ┌──────────────────────────────────┐ │
│  │ Triggers + functions      │    │ Masked views (staging.*_masked)  │ │
│  │ log_pii_write()           │    │ CASE session_user WHEN ... CASE  │ │
│  │ read_user_pii()           │    └─────────────┬────────────────────┘ │
│  │ read_users_pii_bulk()     │                  │                      │
│  └──────┬────────────────────┘                  │                      │
│         │ AFTER INSERT/UPDATE/DELETE            │                      │
│         ▼                                       ▼                      │
│  ┌─────────────────────┐         ┌──────────────────────────────────┐ │
│  │ raw.raw_users       │         │  3 Postgres roles                │ │
│  │ raw.raw_orders      │         │  pii_officer / analyst /          │ │
│  │ raw.raw_products    │         │  ml_engineer                     │ │
│  └─────────────────────┘         └──────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────────┘
          ▲
          │ async cascade (Layer D)
          │
┌─────────┴───────────────────────────────────────────────────────────────┐
│            GDPR SERVICE :8094 (FastAPI + asyncpg + pymysql)             │
│  POST /gdpr/forget-request  →  BackgroundTask                           │
│                                  ├─ UPDATE MySQL anonymize              │
│                                  ├─ UPDATE Postgres anonymize           │
│                                  └─ POST telegram-bridge notify         │
└─────────────────────────────────────────────────────────────────────────┘
                                                  │
                                                  ▼
                                       ┌─────────────────────┐
                                       │ telegram-bridge:8088│  ──▶  User Telegram
                                       │ (existing service)  │
                                       └─────────────────────┘
                                                  ▲
                                                  │ alerts khi
                                                  │ policy violations
                                                  │ (Sprint 3 stretch)
                                                  │
              CONTRACTS YAML  ─────────────────────┘
              contracts/*.contract.yml
              (single source of truth, shared với Data Contracts Platform)
```

## 2. Component breakdown

| # | File | LOC | Vai trò | Layer |
|---|---|---|---|---|
| 1 | [governance/CLASSIFICATIONS.md](CLASSIFICATIONS.md) | ~60 | 4 levels doc + VN BVDLCN mapping | A |
| 2 | [tools/governance/patterns.py](../tools/governance/patterns.py) | ~180 | 3 detectors (regex, name, semantic) + aggregator | A |
| 3 | [tools/governance/detect_pii.py](../tools/governance/detect_pii.py) | ~250 | CLI scanner MySQL + Postgres | A |
| 4 | [postgres/init/05-audit-schema.sql](../postgres/init/05-audit-schema.sql) | ~120 | 4 audit tables + seed registry | B |
| 5 | [postgres/init/06-audit-triggers.sql](../postgres/init/06-audit-triggers.sql) | ~140 | Write trigger + read functions + 2 views | B |
| 6 | [postgres/init/07-governance-roles.sql](../postgres/init/07-governance-roles.sql) | ~60 | 3 roles + grants + helper function | C |
| 7 | [tools/governance/generate_masked_views.py](../tools/governance/generate_masked_views.py) | ~180 | Contract → masked SQL view generator | C |
| 8 | [services/gdpr_service/app.py](../services/gdpr_service/app.py) | ~250 | FastAPI async cascade endpoint | D |
| 9 | [governance/policies/no-pii-in-marts.yml](policies/no-pii-in-marts.yml) | ~30 | Forbid PII references in marts | E |
| 10 | [governance/policies/audit-required.yml](policies/audit-required.yml) | ~30 | PII tables phải có trigger | E |
| 11 | [governance/policies/masking-coverage.yml](policies/masking-coverage.yml) | ~30 | PII columns cần masking_policy | E |
| 12 | [governance/policies/gdpr-staleness.yml](policies/gdpr-staleness.yml) | ~30 | GDPR ticket SLA 72h | E |
| 13 | [tools/governance/check_policies.py](../tools/governance/check_policies.py) | ~280 | Policy dispatcher + violation writer | E |
| 14 | [services/compliance_ui/app.py](../services/compliance_ui/app.py) | ~200 | FastAPI + Jinja routes (5 pages + 1 API) | F |
| 15 | [services/compliance_ui/templates/](../services/compliance_ui/templates/) | ~300 | 6 Jinja templates, dark theme | F |

Tổng: ~2300 LOC. Reuse pattern từ:
- `tools/contracts/generate_dbt_sources.py` → `generate_masked_views.py`
- `services/contract_registry/` → `services/compliance_ui/`
- `monitoring/telegram_bridge` → `gdpr_service` notification path

## 3. Layer-by-layer detail

### 3.1 Layer A — PII Detection

**Mục đích**: Tự động phát hiện PII columns trong MySQL + Postgres, tránh việc
human bỏ sót column nhạy cảm trong contract YAML.

**Input**:
- MySQL `INFORMATION_SCHEMA.COLUMNS` (24 columns đối với ShopVN)
- Postgres `information_schema.columns` schema `raw` (38 columns)
- `contracts/*.contract.yml` semantic + description text

**Process** (3 detectors chạy parallel):
```
for each (table, column) in DB:
    matches = []
    # Detector 1: column name heuristic
    matches += classify_by_column_name(column)
        # COLUMN_NAME_PATTERNS: 16 patterns
        # vd: "email" → ("email", "confidential", 0.95)
    # Detector 2: semantic hint từ contract
    semantic_text = contract_hints.get(table, {}).get(column)
    matches += classify_by_semantic(semantic_text)
        # SEMANTIC_HINTS: 9 hints
        # vd: "RFC 5322" → ("RFC 5322", "confidential", 0.95)
    # Detector 3: sample 100 values, run regex
    values = sample_values(table, column, n=100)
    for v in values: matches += classify_by_value(v)
        # REGEX_PATTERNS: 8 patterns
        # vd: email regex matches "abc@xyz.com" → ("email", "confidential", 0.95)
    # ≥ 30% hit rate → flag column
    verdict = aggregate_matches(matches)
        # Max classification wins (restricted > confidential > internal > public)
```

**Output**: `governance/pii_inventory.json` với cấu trúc:
```json
{
  "scanner_version": "0.1.0",
  "sources": {
    "mysql": {
      "users": {
        "email": {
          "classification": "confidential",
          "detectors_used": ["column_name", "regex", "semantic"],
          "confidence": 0.96,
          "patterns_matched": ["PII", "RFC 5322", "email"]
        }
      }
    },
    "postgres": { ... }
  },
  "summary": {
    "total_pii_columns": 9,
    "by_classification": {"confidential": 9, "restricted": 0}
  }
}
```

**Demo**:
```bash
make governance-scan
# → Total PII columns: 9
# → 3 known (email/full_name/phone) + 1 discovered (raw_events.ip_address)
#   + 2 false positives (page_url, user_agent matching "age" substring)
```

**Code path quan trọng**:
- [patterns.py:REGEX_PATTERNS](../tools/governance/patterns.py) — 8 regex (email, vn_phone, vn_national_id, ...)
- [patterns.py:COLUMN_NAME_PATTERNS](../tools/governance/patterns.py) — 16 keyword groups
- [patterns.py:aggregate_matches()](../tools/governance/patterns.py) — pick max severity từ matches
- [detect_pii.py:scan_column()](../tools/governance/detect_pii.py) — 3-detector orchestrator
- [detect_pii.py:load_contract_hints()](../tools/governance/detect_pii.py) — parse YAML semantic

### 3.2 Layer B — Audit Logging

**Mục đích**: Bắt buộc theo BVDLCN Art. 30 (records of processing) — mọi
truy cập tới PII phải log để DPO trace được "ai làm gì lúc nào".

**Input**:
- SQL UPDATE/INSERT/DELETE trên `raw.raw_users` từ bất kỳ source nào
  (application, CDC, GDPR cascade, manual psql)
- SELECT thông qua function `audit.read_user_pii(id)` hoặc `read_users_pii_bulk()`

**Process**:
```sql
-- Khi UPDATE chạy:
UPDATE raw.raw_users SET phone = '+84...' WHERE user_id = 1;
    │
    │ AFTER UPDATE FOR EACH ROW
    ▼
EXECUTE FUNCTION audit.log_pii_write()
    │
    ├─ Query audit.pii_columns_registry để biết PII columns của table
    │    SELECT array_agg(column_name), MAX(classification)
    │    FROM audit.pii_columns_registry
    │    WHERE schema_name='raw' AND table_name='raw_users'
    │    → {email, full_name, phone}, 'confidential'
    │
    ├─ Nếu trống → return early (table không có PII registered)
    │
    └─ INSERT vào audit.access_log
        - session_user, application_name, inet_client_addr
        - schema/table/operation (UPDATE)
        - pii_columns array
        - LEFT(current_query(), 500)
```

**Note: PostgreSQL không hỗ trợ SELECT trigger native.** Thay vào đó dùng
SECURITY DEFINER function: caller phải gọi `audit.read_user_pii()` thay vì
`SELECT * FROM raw_users` — function tự log access trước khi return data.

**Output**: Append-only `audit.access_log` rows.

**Demo**:
```bash
# UPDATE → trigger fires
docker exec shopvn-postgres psql -U postgres -d warehouse -c \
  "UPDATE raw.raw_users SET tier='gold' WHERE user_id=1;"

# Read via function → logged
docker exec shopvn-postgres psql -U postgres -d warehouse -c \
  "SELECT * FROM audit.read_user_pii(1);"

# Check audit
make governance-audit-log
```

**Code path quan trọng**:
- [05-audit-schema.sql:audit.access_log](../postgres/init/05-audit-schema.sql) — main append-only table với 4 indexes
- [05-audit-schema.sql:pii_columns_registry](../postgres/init/05-audit-schema.sql) — catalog seeded từ contract
- [06-audit-triggers.sql:log_pii_write()](../postgres/init/06-audit-triggers.sql) — trigger function
- [06-audit-triggers.sql:read_user_pii()](../postgres/init/06-audit-triggers.sql) — SECURITY DEFINER function
- [06-audit-triggers.sql:v_recent_pii_access](../postgres/init/06-audit-triggers.sql) — convenience view (7 ngày qua)

### 3.3 Layer C — Masking Views

**Mục đích**: Analyst cần xem data nhưng KHÔNG cần xem email/phone thật.
ML engineer cần email để join nhưng KHÔNG cần plaintext. Masking views giải
quyết bằng cách render different output theo `session_user`.

**Input**:
- `contracts/users.contract.yml` với fields có `classification: confidential` + `masking_policy: partial`
- 3 roles đã tạo: `pii_officer`, `analyst`, `ml_engineer`

**Process**:
```python
# generate_masked_views.py:contract_to_view_sql()
for field in contract.schema.fields:
    if field.masking_policy == "none":
        select_parts.append(field.name)  # no transform
    else:
        template = get_template(field.name, field.masking_policy)
        # Template chọn theo column name + policy:
        #   ("email", "partial") → regex replace 'ab***@'
        #   ("phone", "partial") → '+8412***890'
        #   ("name", "partial")  → 'Nguyen V***'
        #   ("any", "hash")      → md5(value)
        #   ("any", "full")      → NULL
        select_parts.append(template.format(col=field.name))
```

**Generated SQL** (excerpt từ `governance/_generated/masked_views.sql`):
```sql
CREATE VIEW staging.users_masked AS
SELECT
    user_id,
    CASE
        WHEN session_user IN ('postgres', 'pii_officer') THEN email
        WHEN session_user = 'ml_engineer' THEN md5(email)::varchar
        ELSE regexp_replace(email, '^(.{2}).*@', '\1***@')
    END AS email,
    -- tương tự cho full_name, phone
    country, tier, created_at, updated_at
FROM raw.raw_users;

GRANT SELECT ON staging.users_masked TO pii_officer, analyst, ml_engineer;
```

**Output**: 3 different views cho cùng query, phụ thuộc session_user:

| Role | email | full_name | phone |
|---|---|---|---|
| postgres | `cassandra53@example.net` | `Deborah Freeman` | `4169400524` |
| analyst | `ca***@example.net` | `Deborah ***` | `4169***524` |
| ml_engineer | `b7cfa60741fdbe...` | `3e44e21970...` | `c9a8b3...` |

**Demo**:
```bash
make governance-demo-roles  # show 3 outputs side-by-side
```

**Code path quan trọng**:
- [generate_masked_views.py:MASKING_TEMPLATES](../tools/governance/generate_masked_views.py) — 5 CASE templates
- [generate_masked_views.py:contract_to_view_sql()](../tools/governance/generate_masked_views.py) — render 1 view
- [07-governance-roles.sql:DO block](../postgres/init/07-governance-roles.sql) — conditional CREATE ROLE
- [07-governance-roles.sql:current_role_level()](../postgres/init/07-governance-roles.sql) — helper STABLE function

### 3.4 Layer D — GDPR Forget Service

**Mục đích**: Implement BVDLCN Art. 16 + GDPR Art. 17 ("right to be forgotten").
User yêu cầu xóa data → anonymize PII trên mọi data store (OLTP + warehouse),
PRESERVE order history cho revenue analytics (referential integrity).

**Input**:
```
POST http://localhost:8094/gdpr/forget-request
Content-Type: application/json
{
  "user_id": 4521,
  "requested_by": "support@shopvn.local",
  "reason": "User email 19/06/2026 - BVDLCN Art. 16"
}
```

**Process** (async):
```
endpoint create_forget_request()
    │
    ├─ Validate user exists trong MySQL
    │   SELECT user_id FROM users WHERE user_id = 4521
    │
    ├─ Generate ticket_id = "gdpr-{uuid_short}"
    │
    ├─ INSERT audit.gdpr_log (status='pending', requested_by, reason)
    │
    ├─ Return 202 Accepted + ticket_id
    │
    └─ background_tasks.add_task(execute_forget_cascade, ticket_id, user_id)

execute_forget_cascade()  ── chạy async ──
    │
    ├─ UPDATE gdpr_log status='in_progress'
    │
    ├─ STEP 1: MySQL anonymize
    │   UPDATE users
    │   SET email = 'forgotten_4521@anonymized.local',
    │       full_name = '[FORGOTTEN]',
    │       phone = NULL
    │   WHERE user_id = 4521
    │   → affected["mysql.users"] = 1
    │
    ├─ STEP 2: Postgres warehouse force-update
    │   (không đợi CDC propagate để deterministic latency)
    │   UPDATE raw.raw_users SET ... WHERE user_id = 4521
    │   → AFTER UPDATE trigger fires → audit.access_log gets row
    │   → affected["postgres.raw_users"] = 1
    │
    ├─ STEP 3: UPDATE gdpr_log status='completed', affected_rows=$JSONB
    │
    └─ STEP 4: notify_telegram() → POST telegram-bridge /custom
        "✅ GDPR Forget completed, ticket gdpr-xxx, affected {mysql:1, postgres:1}"
```

**Output**:
- Anonymized user trong MySQL + Postgres
- `audit.gdpr_log` ticket completed với latency
- `audit.access_log` auto-captures UPDATE event (bonus chain)
- Telegram notification
- **Orders preserved**: `SELECT COUNT(*) FROM raw_orders WHERE user_id=4521` vẫn = 23

**Demo**:
```bash
# Submit
curl -X POST http://localhost:8094/gdpr/forget-request \
  -H "Content-Type: application/json" \
  -d '{"user_id": 100, "requested_by": "dpo@shopvn.local", "reason": "test"}'

# Check status
curl http://localhost:8094/gdpr/forget-status/gdpr-xxx

# Audit
make gdpr-audit  # list 50 recent tickets
```

**Code path quan trọng**:
- [gdpr_service/app.py:execute_forget_cascade()](../services/gdpr_service/app.py) — async pipeline
- [gdpr_service/app.py:notify_telegram()](../services/gdpr_service/app.py) — best-effort POST
- [gdpr_service/app.py:create_forget_request()](../services/gdpr_service/app.py) — validation + ticket creation
- [05-audit-schema.sql:gdpr_log](../postgres/init/05-audit-schema.sql) — ticket storage với status enum

### 3.5 Layer E — Policy Engine

**Mục đích**: Codify governance rules thành YAML files → tự động enforce ở
CI time hoặc qua Airflow DAG. Tránh "tribal knowledge" — mọi rule được
version-controlled.

**Input**:
- `governance/policies/*.yml` (4 policies hiện tại)
- DB state (`audit.pii_columns_registry`, `audit.gdpr_log`, `pg_trigger`)
- Contract YAML files
- dbt model SQL files

**Process**:
```python
# check_policies.py:main()
for policy_file in policies_dir.glob("*.yml"):
    policy = yaml.safe_load(policy_file)
    if not policy.get("enabled"): skip
    rule_type = policy["rule"]["type"]
    checker = CHECKERS[rule_type]  # 4 types support
    violations = checker(policy, ...)

CHECKERS = {
    "forbidden_columns": check_forbidden_columns,
        # Glob target_pattern, regex search PII column names,
        # exempt nếu wrapped trong md5()/regexp_replace() hoặc reference _masked view
    "audit_coverage": check_audit_coverage,
        # PII tables phải có trigger trg_audit_*_write attached
    "field_attribute_required": check_field_attribute_required,
        # Contract field có classification ∈ {confidential,restricted}
        # phải có masking_policy != none
    "ticket_sla": check_ticket_sla,
        # GDPR tickets pending > N hours → violation
}

# After all checkers:
write_violations_to_db(pg, all_violations):
    # 1. Mark previous violations của các policies này → resolved=TRUE
    UPDATE audit.policy_violations
    SET resolved=TRUE, resolved_by='check_policies-rerun'
    WHERE policy_name IN (...) AND NOT resolved
    # 2. INSERT new violations
    INSERT audit.policy_violations(policy_name, severity, target, description)

# Exit code 1 nếu có severity=error violations → CI fail
```

**Output**:
- Rows trong `audit.policy_violations` table
- Stdout summary với pass/fail counts
- Non-zero exit code khi có error severity

**Demo**:
```bash
make policy-check
# → 3 violations từ dbt/models/marts/dim_users.sql:27-29
#    (email/full_name/phone referenced unmasked)
# → Exit code 1 (would fail CI)
```

**Code path quan trọng**:
- [check_policies.py:CHECKERS](../tools/governance/check_policies.py) — dispatch dict
- [check_policies.py:check_forbidden_columns()](../tools/governance/check_policies.py) — file scanning logic
- [check_policies.py:check_audit_coverage()](../tools/governance/check_policies.py) — pg_trigger query
- [check_policies.py:write_violations_to_db()](../tools/governance/check_policies.py) — resolve-then-insert pattern
- [policies/no-pii-in-marts.yml](policies/no-pii-in-marts.yml) — example forbidden_columns
- [policies/audit-required.yml](policies/audit-required.yml) — example audit_coverage
- [policies/masking-coverage.yml](policies/masking-coverage.yml) — example field_attribute
- [policies/gdpr-staleness.yml](policies/gdpr-staleness.yml) — example ticket_sla

### 3.6 Layer F — Compliance Dashboard

**Mục đích**: 1 entry point cho DPO/auditor xem realtime compliance posture.
Không cần SQL, không cần CLI, mở browser là thấy.

**Input**: HTTP GET requests trên port 8093.

**Process**:
```python
# compliance_ui/app.py mỗi route:
@app.get("/")
async def index(request):
    score = await get_compliance_score()      # weighted 0-100
    violations = await get_policy_violations()
    gdpr = await get_gdpr_tickets()
    recent_access = await get_recent_access(10)
    return templates.TemplateResponse("index.html", {
        "request": request,
        "score": score,
        ...
    })

get_compliance_score():
    score = 0
    # 30 nếu audit coverage = 100%
    score += 30 * (pii_tables_with_audit / pii_tables_total)
    # 30 nếu active errors = 0
    score += max(0, 30 - active_errors * 5)
    # 20 nếu pending GDPR < 5
    score += max(0, 20 - max(0, pending_gdpr - 5))
    # 20 nếu warnings ≤ 3
    score += max(0, 20 - max(0, active_warns - 3) * 2)
```

**Output**: 5 HTML pages + 1 JSON API:

| Route | Purpose |
|---|---|
| `GET /` | Overview: score circle, recent violations, recent GDPR, recent access |
| `GET /pii-inventory` | Table mọi PII columns + classification + masking |
| `GET /access-audit` | Recent 200 PII accesses (DPO scrutiny) |
| `GET /gdpr-requests` | All forget tickets queue + latency |
| `GET /policy-violations` | Active + resolved violations |
| `GET /api/score` | JSON metrics cho external dashboards |

**Demo**:
```bash
# Open trong browser
open http://localhost:8093  # macOS
start http://localhost:8093  # Windows

# Or curl API
curl http://localhost:8093/api/score | jq
# → {"score": 85, "audit_coverage_pct": 100.0, ...}
```

**Code path quan trọng**:
- [compliance_ui/app.py:get_compliance_score()](../services/compliance_ui/app.py) — weighted scoring
- [compliance_ui/app.py:get_pii_inventory()](../services/compliance_ui/app.py) — read pii_columns_registry
- [compliance_ui/app.py:get_recent_access()](../services/compliance_ui/app.py) — last 100 PII accesses
- [compliance_ui/templates/base.html](../services/compliance_ui/templates/base.html) — dark theme + nav
- [compliance_ui/templates/index.html](../services/compliance_ui/templates/index.html) — score circle CSS gradient

## 4. End-to-end scenarios

### Scenario A — DPO weekly compliance review

```
Mon 9:00 AM: DPO mở http://localhost:8093
  │
  ├─ Score circle: 85/100 (yellow zone)
  ├─ Audit Coverage: 100% (1/1 PII tables)
  ├─ Active errors: 3
  ├─ GDPR Completed: 1, Pending: 0
  └─ PII Accesses 7d: 4
  │
  ▼
Click "Policy Violations" tab
  │
  └─ Thấy 3 active violations từ "no-pii-in-marts":
       Target: dbt/models/marts/dim_users.sql:27-29
       Description: email/full_name/phone referenced unmasked
  │
  ▼
Click "Access Audit" tab
  │
  └─ Thấy 4 recent PII accesses:
       UPDATE bởi gdpr-service (cascade)
       SELECT bởi compliance test
       SELECT bởi audit.read_user_pii()
  │
  ▼
Action: forward link tới data-team-lead
  "3 violations cần fix trong sprint này, deadline policy-gdpr 30 ngày"
```

### Scenario B — User exercise right to be forgotten (BVDLCN Art. 16)

```
T+0:   User email support@shopvn.local "Yêu cầu xoá tài khoản"
T+5m:  Support nhân viên access internal API
       POST http://localhost:8094/gdpr/forget-request
         {"user_id": 4521,
          "requested_by": "support@shopvn.local",
          "reason": "User email 19/06/2026 - BVDLCN Art. 16"}
T+5m+10ms: API returns 202 + ticket_id "gdpr-bbd3dcbed03d"
T+5m+50ms: BackgroundTask completes:
           MySQL: email='forgotten_4521@anonymized.local'
           Postgres: same
           Telegram alert tới #compliance: "✅ Forget completed"
T+5m+60ms: audit.gdpr_log status=completed, latency_ms=59
           audit.access_log: 1 row UPDATE từ trigger fire
T+5m+1s:   Support reply user "Đã xử lý, ticket #gdpr-bbd3dcbed03d"
T+1h:      DPO mở Compliance UI /gdpr-requests
           Thấy ticket completed, latency 59ms (well within 72h SLA)
           Verify: GET /api/score → score vẫn 85, no new violations
T+24h:     Verify no leak:
           docker exec ... psql -c "SELECT email FROM raw_users WHERE user_id=4521"
           → "forgotten_4521@anonymized.local" (anonymized)
           docker exec ... psql -c "SELECT COUNT(*) FROM raw_orders WHERE user_id=4521"
           → 23 (revenue history preserved)
```

### Scenario C — Backend dev PR vi phạm policy

```
Day 1, 14:00: Backend dev tạo PR thêm dbt/models/marts/fct_email_campaign.sql:
  SELECT user_id, email, campaign_id FROM raw.raw_users JOIN ...
                  ^^^^^ unmasked PII!

Day 1, 14:01: GitHub Action chạy (CI workflow contracts-ci.yml + tương tự):
  $ python -m tools.governance.check_policies --all
  [*] Loaded 4 policies
    [OK] audit-required            → 0 violations
    [OK] gdpr-staleness            → 0 violations
    [OK] masking-coverage          → 0 violations
    [FAIL] no-pii-in-marts         → 1 violation (error)
  [OK] Wrote 1 violation to audit.policy_violations

  === Violations detail ===
    [ERROR] no-pii-in-marts
    Target: dbt/models/marts/fct_email_campaign.sql:1
    → PII column `email` (classification: confidential) được reference trực tiếp

  $ echo $?
  1                           # exit code → CI fails

Day 1, 14:02: PR Action posts comment:
  ❌ Policy violation: no-pii-in-marts
  fct_email_campaign.sql:1 - PII column `email` not masked
  Fix: Reference staging.users_masked instead of raw.raw_users

Day 1, 14:30: Dev edits SQL:
  - FROM raw.raw_users
  + FROM staging.users_masked
  Push commit

Day 1, 14:31: CI re-runs:
    [OK] no-pii-in-marts → 0 violations
  Previous violation marked resolved=TRUE, resolved_by=check_policies-rerun
  Exit code 0 → CI passes → PR merge enabled

Day 2, 9:00 AM: DPO weekly review → score still 100/100 trong category này
```

## 5. Data flow diagrams

### 5.1 PII Detection cascade

```
CLI scanner          MySQL              Postgres           Contracts YAML
   │                    │                    │                    │
   │ list_columns()     │                    │                    │
   ├───────────────────▶│                    │                    │
   │◀──[24 cols dict]───┤                    │                    │
   │                    │                    │                    │
   │ list_columns(schema=raw)                │                    │
   ├──────────────────────────────────────▶│                       │
   │◀──[38 cols dict]──────────────────────┤                       │
   │                    │                    │                    │
   │ load_contract_hints()                                         │
   ├──────────────────────────────────────────────────────────────▶│
   │◀──[{users: {email: "PII RFC 5322", ...}, products: ..., orders: ...}]─┤
   │                    │                    │                    │
   │ for each column:                                              │
   │   sample 100 values                                           │
   ├───────────────────▶│ SELECT col LIMIT 100                     │
   │◀──[values list]────┤                                          │
   │   ├─ classify_by_column_name(col)  → matches                  │
   │   ├─ classify_by_semantic(hint)    → matches                  │
   │   ├─ classify_by_value(v) ∀v       → matches if ≥30%          │
   │   └─ aggregate_matches() → verdict                            │
   │                                                               │
   │ write governance/pii_inventory.json                           │
   ▼
```

### 5.2 GDPR forget cascade (sequence diagram)

```
Client  GDPR API  MySQL  Postgres  TelegramBridge  audit.gdpr_log  audit.access_log
   │       │        │        │            │              │                  │
   │ POST  │        │        │            │              │                  │
   ├──────▶│        │        │            │              │                  │
   │       │ SELECT user_id  │            │              │                  │
   │       ├───────▶│        │            │              │                  │
   │       │◀───────┤        │            │              │                  │
   │       │                 │ INSERT pending             │                  │
   │       ├──────────────────────────────────────────────▶│                  │
   │       │ return ticket_id│            │              │                  │
   │◀──202─┤        │        │            │              │                  │
   │       │ ── BackgroundTask spawned ──│              │                  │
   │       │                 │ UPDATE status=in_progress  │                  │
   │       ├──────────────────────────────────────────────▶│                  │
   │       │ UPDATE users anonymize       │              │                  │
   │       ├───────▶│        │            │              │                  │
   │       │◀──[1]──┤        │            │              │                  │
   │       │                 │            │              │                  │
   │       │        │        │ UPDATE raw_users anonymize │                  │
   │       ├──────────────────▶│         │              │                  │
   │       │        │        │ ┌── trigger ──┐           │                  │
   │       │        │        │ │ INSERT row  │ ─────────────────────────────▶│
   │       │        │        │ └─────────────┘           │                  │
   │       │◀──[1 row affected]                          │                  │
   │       │                 │ UPDATE status=completed   │                  │
   │       │                 │ affected_rows={mysql:1,pg:1}                 │
   │       ├──────────────────────────────────────────────▶│                  │
   │       │ POST /custom "Forget completed"             │                  │
   │       ├──────────────────────────▶│                 │                  │
   │       │                 │        │ → User Telegram │                  │
   │       │                                             │                  │
   │ GET forget-status/{id}                              │                  │
   ├──────▶│ SELECT from gdpr_log                        │                  │
   │       ├──────────────────────────────────────────────▶│                  │
   │       │◀──[completed, latency=59ms]                 │                  │
   │◀─OK───┤                                             │                  │
```

### 5.3 Policy check trong CI

```
GitHub PR    GitHub Action       check_policies.py   Contracts dir    Postgres
   │              │                    │                  │              │
   │ open PR      │                    │                  │              │
   ├─────────────▶│                    │                  │              │
   │              │ python -m tools.governance.check_policies --all      │
   │              ├───────────────────▶│                  │              │
   │              │                    │ load 4 YAML      │              │
   │              │                    ├─────────────────▶│              │
   │              │                    │◀──[4 policies]───┤              │
   │              │                    │                  │              │
   │              │                    │ for each policy: dispatch checker
   │              │                    │                                 │
   │              │                    │ forbidden_columns:              │
   │              │                    │   load contracts → PII cols set │
   │              │                    │   glob dbt/models/marts/*.sql   │
   │              │                    │   regex search "email|phone|..."│
   │              │                    │   → 3 violations                │
   │              │                    │                                 │
   │              │                    │ audit_coverage:                 │
   │              │                    │   query pii_columns_registry    │
   │              │                    ├────────────────────────────────▶│
   │              │                    │◀──[1 PII table]─────────────────┤
   │              │                    │   query information_schema.triggers
   │              │                    ├────────────────────────────────▶│
   │              │                    │◀──[1 triggered]─────────────────┤
   │              │                    │   → 0 violations                │
   │              │                    │                                 │
   │              │                    │ field_attribute_required:       │
   │              │                    │   contracts → 0 violations      │
   │              │                    │                                 │
   │              │                    │ ticket_sla:                     │
   │              │                    │   SELECT pending tickets        │
   │              │                    ├────────────────────────────────▶│
   │              │                    │◀──[0 pending]───────────────────┤
   │              │                    │                                 │
   │              │                    │ write_violations_to_db():       │
   │              │                    │   UPDATE old → resolved         │
   │              │                    ├────────────────────────────────▶│
   │              │                    │   INSERT 3 new violations       │
   │              │                    ├────────────────────────────────▶│
   │              │                    │ exit code = 1 (had errors)      │
   │              │◀──[exit 1]─────────┤                                 │
   │              │ post comment       │                                 │
   │ CI ✗ failed  │                    │                                 │
   │◀─────────────┤                    │                                 │
```

## 6. Coexistence với Data Contracts Platform

Hai stacks chia sẻ `contracts/*.yml` làm single source of truth. Quan hệ:

| Concern | Data Contracts | Data Governance |
|---|---|---|
| **SoT location** | `contracts/*.yml` | `contracts/*.yml` (reuse) |
| **Schema validation** | Field types vs MySQL | PII flags + classification vs DB state |
| **Generators** | Avro, dbt sources, GE suites | Masked views, PII registry seed |
| **Storage tables** | `metadata.*` (quality_check_results, pipeline_runs) | `audit.*` (access_log, gdpr_log, etc.) |
| **Web UI** | Contract Registry :8089 | Compliance UI :8093 |
| **Tooling** | `tools/contracts/` | `tools/governance/` |
| **CI workflow** | `contracts-ci.yml` | (future) `governance-ci.yml` |
| **Alerts** | SLA breach via `contracts_sla_check` DAG | Policy violation via `check_policies` |
| **Notifications** | telegram-bridge `/custom` | telegram-bridge `/custom` (shared) |

**Dependency direction**: Governance phụ thuộc Contracts (đọc YAML), KHÔNG ngược lại.

**Change propagation**: Edit contract YAML → cần re-run:
1. `make contracts-generate` (regenerate Avro + dbt sources + GE)
2. `make governance-scan` (re-detect PII)
3. `make governance-views-generate && make governance-views-apply` (regenerate masked views)
4. `make policy-check` (re-validate)
5. Optionally: refresh `audit.pii_columns_registry` seed nếu classification thay đổi

## 7. Authorization model

```
session_user         classification access            audit tracking         notes
───────────────────────────────────────────────────────────────────────────────────────
postgres (admin)     restricted (all)                 + access_log trigger    Bypass intended
pii_officer (DPO)    restricted + audit logs           + access_log trigger   Full transparency
analyst              masked confidential               via function only     Partial mask
ml_engineer          md5-hashed confidential           via function only     Consistent hash
others               public only                       N/A                    Default reject
```

**Code path**: `CASE session_user WHEN ... THEN ...` trong masked views.
Source: [generate_masked_views.py:MASKING_TEMPLATES](../tools/governance/generate_masked_views.py).

**Bypass paths**:
- `pii_officer` connect → SELECT raw.raw_users → trigger NEM ép log
- `analyst` connect → SELECT staging.users_masked → see masked
- `analyst` SELECT raw.raw_users → permission denied (GRANT chưa cho)

## 8. Failure modes & graceful degradation

| Failure | Behavior | Recovery |
|---|---|---|
| Scanner không connect MySQL | Inventory file vẫn chứa Postgres results, MySQL section = `_error` | `make governance-scan-postgres` để partial scan |
| GDPR cascade fail step 2 (MySQL OK, Postgres fail) | Inconsistent state (data có thể không đồng bộ) | Ticket marked `failed`, error_message set, Telegram alert. Manual cleanup: rerun cascade hoặc UPDATE Postgres tay |
| Policy check fail (Postgres down) | `audit_coverage` + `ticket_sla` SKIP với warning, file-based checkers vẫn run | Re-run `make policy-check` khi DB up |
| Compliance UI postgres unreachable | All routes return 500 (asyncpg ConnectionError) | `docker compose restart compliance-ui` sau khi DB up |
| Masked view: source table không tồn tại | View tạo OK nhưng SELECT fail with "relation not exist" | Apply CDC migrations + ensure `raw_users` exists trước |
| Trigger không fire | Silent (registry rỗng → function return early) | Verify `SELECT * FROM audit.pii_columns_registry` không rỗng |
| Telegram notify fail trong cascade | Log warning, cascade vẫn complete | Best-effort by design — không fail toàn flow vì notify |
| Multiple concurrent forget requests cho cùng user | Race condition possible | UNIQUE constraint trên `gdpr_log.user_id` chưa enforce — TODO Sprint 4 |

## 9. Debugging cheatsheet

```bash
# Compliance score thấp - phân tích metrics
curl -s http://localhost:8093/api/score | python -m json.tool

# Mọi active violations
make policy-violations

# Audit log gần đây (last 20)
make governance-audit-log

# Audit summary daily
make governance-audit-summary

# PII registry
make governance-pii-registry

# GDPR queue + history
make gdpr-audit

# Re-scan PII (nếu thêm column mới vào MySQL)
make governance-scan

# Re-generate masked views (nếu sửa contract YAML)
make governance-views-generate
make governance-views-apply

# Demo 3 roles side-by-side
make governance-demo-roles

# Container logs realtime
docker logs -f shopvn-compliance-ui
docker logs -f shopvn-gdpr-service

# Verify trigger attached
docker exec shopvn-postgres psql -U postgres -d warehouse -c \
  "SELECT trigger_name, event_object_schema, event_object_table
     FROM information_schema.triggers
    WHERE trigger_name LIKE 'trg_audit_%'"

# Verify roles tồn tại
docker exec shopvn-postgres psql -U postgres -d warehouse -c \
  "SELECT rolname, rolconnlimit FROM pg_roles
    WHERE rolname IN ('pii_officer','analyst','ml_engineer')"

# Test GDPR endpoint health
curl -s http://localhost:8094/health

# Force resolve a violation (manual)
docker exec shopvn-postgres psql -U postgres -d warehouse -c \
  "UPDATE audit.policy_violations
      SET resolved=TRUE, resolved_at=NOW(), resolved_by='manual-dpo'
    WHERE violation_id=3"

# Reset audit log (TEST ENV ONLY!)
docker exec shopvn-postgres psql -U postgres -d warehouse -c \
  "TRUNCATE audit.access_log"
```

## 10. Extension guide

### Thêm 1 entity contract mới (vd: `payments`)

```
1. Tạo contracts/payments.contract.yml
   - Đầy đủ fields với classification + masking_policy nếu PII
   - Ví dụ: card_last_4 → classification: confidential, masking_policy: partial

2. Thêm payments table vào:
   - mysql/init/01-app-schema.sql (CREATE TABLE)
   - postgres/init/02-warehouse-schemas.sql (CREATE TABLE raw_payments)
   - Apply migrations

3. Update CDC consumer data_generator/cdc_consumer_mysql.py
   - Thêm topic 'shopvn.shopvn_app.payments'
   - Thêm row_from_event branch + UPSERT_SQL entry

4. Re-scan PII:
   make governance-scan
   # → verify pii_inventory.json có payments columns

5. Update audit.pii_columns_registry:
   docker exec ... psql -c "INSERT INTO audit.pii_columns_registry ...
                            VALUES ('raw','raw_payments','card_last_4',
                                    'confidential','partial',
                                    'contract:payments.contract.yml')"

6. Regenerate masked views:
   make governance-views-generate
   make governance-views-apply
   # → tạo staging.payments_masked

7. Attach audit trigger cho table mới:
   docker exec ... psql -c "
     CREATE TRIGGER trg_audit_raw_payments_write
       AFTER INSERT OR UPDATE OR DELETE ON raw.raw_payments
       FOR EACH ROW EXECUTE FUNCTION audit.log_pii_write();"

8. Re-run policy check:
   make policy-check
   # → verify 0 new violations cho payments

9. Compliance UI refresh tự động (read-only queries — không cần restart)
```

### Thêm 1 policy mới

```
1. Tạo governance/policies/my-policy.yml theo format có sẵn
   - apiVersion, kind, metadata, severity, applies_to, enabled
   - rule.type ∈ {forbidden_columns, audit_coverage,
                  field_attribute_required, ticket_sla}
   - violation_message + remediation

2. Nếu rule type CHƯA support → add checker function vào
   tools/governance/check_policies.py:
     def check_my_type(policy, ...):
         violations = []
         # implement logic
         return violations
     CHECKERS["my_type"] = check_my_type

3. Test:
   make policy-check
   # → verify policy chạy + violations write đúng
```

### Thêm 1 role mới (vd: `external_auditor`)

```
1. Edit postgres/init/07-governance-roles.sql:
   DO $$ BEGIN
     IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'external_auditor') THEN
       CREATE ROLE external_auditor LOGIN PASSWORD '...';
     END IF;
   END $$;
   GRANT CONNECT ON DATABASE warehouse TO external_auditor;
   GRANT USAGE ON SCHEMA staging TO external_auditor;

2. Edit tools/governance/generate_masked_views.py MASKING_TEMPLATES:
   Thêm CASE branch:
     WHEN session_user = 'external_auditor' THEN regexp_replace(...)

3. Re-generate + apply:
   make governance-views-generate
   make governance-views-apply

4. Apply roles migration:
   docker cp postgres/init/07-governance-roles.sql shopvn-postgres:/tmp/
   docker exec shopvn-postgres psql -U postgres -f /tmp/07-governance-roles.sql

5. Demo:
   docker exec -e PGPASSWORD=... shopvn-postgres \
     psql -U external_auditor -d warehouse -c \
     "SELECT email FROM staging.users_masked LIMIT 3"
```

### Thêm CI workflow (Sprint 4 backlog)

```yaml
# .github/workflows/governance-ci.yml
on:
  pull_request:
    paths:
      - 'contracts/**'
      - 'dbt/models/marts/**'
      - 'governance/policies/**'

jobs:
  policy-check:
    services:
      postgres: ...
    steps:
      - Checkout
      - Setup Python + pip install
      - Apply migrations: 05-audit-schema.sql, 06-audit-triggers.sql
      - Run: python -m tools.governance.check_policies --all
      - If exit code 1: post PR comment with violations
      - Notify Telegram nếu có severity=error
```

---

**Tổng kết**: Stack ~2300 LOC, 4 services, 6 layers. Mỗi layer độc lập demo
được. Toàn bộ extend-friendly vì pattern reuse từ Data Contracts Platform.
DPO/auditor có 1 entry point (`http://localhost:8093`), dev có 8 Makefile
targets (`make governance-*`, `make gdpr-*`, `make policy-*`).
