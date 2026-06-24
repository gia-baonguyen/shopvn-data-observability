# OpenLineage Integration — Luồng hoạt động chi tiết

Tài liệu giải thích end-to-end OpenLineage integration trong ShopVN: từ event
emit (CDC consumer, GDPR cascade, Airflow OL) tới lineage graph trong Marquez
+ query qua Bot/UI. Dùng để:

- **Onboard data engineer** hiểu lineage concepts (job, dataset, run, facet)
- **Debug** khi job hiện trong Marquez nhưng KHÔNG có inputs/outputs edges
- **Demo cho interviewer** column-level data flow story Netflix/Airbnb-style
- **Mở rộng** thêm 1 producer (dbt, Spark, custom service) vào lineage graph

Tham khảo:
- [services/_shared/OTEL_FLOW.md](../../services/_shared/OTEL_FLOW.md) — OTel + Lineage
  là 2 observability layers complementary (traces = WHEN, lineage = WHAT data)
- [governance/FLOW.md](../../governance/FLOW.md) — Lineage giúp GDPR impact analysis

## 1. Kiến trúc tổng quát

```
┌──────────────────────────────────────────────────────────────────────────┐
│                          DATA PRODUCERS                                   │
│                                                                           │
│  ┌──────────────────────┐   ┌──────────────────────┐                     │
│  │ CDC Consumer         │   │ GDPR Service         │                     │
│  │ data_generator/      │   │ services/            │                     │
│  │ cdc_consumer_mysql.py│   │ gdpr_service/app.py  │                     │
│  │                      │   │                      │                     │
│  │ emit_cdc_flush()     │   │ emit_gdpr_lineage()  │                     │
│  └────────┬─────────────┘   └─────────┬────────────┘                     │
│           │                            │                                  │
│  ┌──────────────────────┐              │                                  │
│  │ Airflow OpenLineage  │              │                                  │
│  │ plugin (auto)        │              │                                  │
│  │ Reads task ops →     │              │                                  │
│  │ extract input/output │              │                                  │
│  └────────┬─────────────┘              │                                  │
└───────────┼───────────────────────────┼──────────────────────────────────┘
            │ POST /api/v1/lineage      │
            │ (OpenLineage spec v1)     │
            ▼                            ▼
┌──────────────────────────────────────────────────────────────────────────┐
│                  MARQUEZ :5000 (lineage backend)                          │
│                                                                           │
│  Stores: namespaces, datasets, jobs, runs, edges                         │
│                                                                           │
│  ┌────────────────────────────────────────────────────────────────────┐ │
│  │  Postgres (marquez DB)                                              │ │
│  │  - namespaces  - datasets  - jobs  - runs  - facets                 │ │
│  └────────────────────────────────────────────────────────────────────┘ │
└──────────────────────────────────────────────────────────────────────────┘
            ▲                            ▲
            │ HTTP GET                   │ HTTP GET
            │ /api/v1/lineage            │ /api/v1/namespaces/.../jobs
            │                            │
┌──────────────────────────┐  ┌──────────────────────────┐
│ Compliance UI :8093      │  │ DataOps Bot :8090        │
│ GET /lineage?table=...   │  │ /lineage <table>         │
│ → render upstream/down   │  │ → format Telegram reply  │
└──────────────────────────┘  └──────────────────────────┘
            ▲                            ▲
            │                            │
   DPO browser            Telegram user (any team)
```

```
                  ┌─────────────────────────────────────────────┐
                  │            MARQUEZ UI :3000                  │
                  │  Visual graph: hover, drill, search          │
                  └─────────────────────────────────────────────┘
                                       ▲
                                       │ for visual exploration
                                       │
                            DPO / Data Engineer browser
```

## 2. Component breakdown

| # | File | LOC | Vai trò | Side |
|---|---|---|---|---|
| 1 | [client.py](client.py) | ~100 | Emit + query helpers cho OpenLineage HTTP API | Library |
| 2 | [emit_cdc.py](emit_cdc.py) | ~60 | CDC consumer-specific emit wrapper | Library |
| 3 | [__init__.py](__init__.py) | 0 | Package marker | Library |
| 4 | [data_generator/cdc_consumer_mysql.py](../../data_generator/cdc_consumer_mysql.py) | +5 lines | Call `emit_cdc_flush()` mỗi flush | Producer |
| 5 | [services/gdpr_service/app.py](../../services/gdpr_service/app.py) | +55 lines | `emit_gdpr_lineage()` function + call trong cascade | Producer |
| 6 | [services/dataops_bot/app.py](../../services/dataops_bot/app.py) | +90 lines | `handle_lineage(chat_id, arg)` command | Consumer |
| 7 | [services/compliance_ui/app.py](../../services/compliance_ui/app.py) | +50 lines | `GET /lineage` route + Marquez query | Consumer |
| 8 | [services/compliance_ui/templates/lineage.html](../../services/compliance_ui/templates/lineage.html) | ~80 | Lineage page (form + upstream + downstream tables) | Consumer |

**Không cần openlineage-python SDK** — dùng raw httpx POST. Lý do: SDK pin
nhiều deps, payload format trivial, control trực tiếp dễ debug.

## 3. OpenLineage concepts giải thích

### 3.1 Anatomy của 1 lineage event

```json
{
  "eventType": "START" | "COMPLETE" | "FAIL",
  "eventTime": "2026-06-19T20:21:30Z",
  "producer": "shopvn-cdc-consumer",
  "schemaURL": "https://openlineage.io/spec/1-0-5/OpenLineage.json",
  "run": {
    "runId": "<uuid v4>",
    "facets": {
      "stats": {"rowsProcessed": 1000, "batchId": "..."}
    }
  },
  "job": {
    "namespace": "cdc",
    "name": "cdc.flush_orders"
  },
  "inputs": [
    {"namespace": "mysql", "name": "shopvn_app.orders"}
  ],
  "outputs": [
    {"namespace": "postgres", "name": "warehouse.raw.raw_orders"}
  ]
}
```

**Job**: 1 transformation step (vd: CDC flush, dbt model run, GDPR cascade).
**Run**: 1 lần execute của job (unique runId). 1 job có nhiều runs.
**Dataset**: 1 entity dữ liệu (table, topic, file). Reference qua (namespace, name).
**Facet**: metadata gắn vào run / job / dataset (custom fields).

### 3.2 Lifecycle: START + COMPLETE pair

```
T+0:  POST event {eventType: START, runId: abc-123, job: cdc.flush_orders,
                  inputs: [mysql.orders], outputs: []}
      → Marquez tạo run record (in_progress)

T+2s: Actual work happens (flush rows)

T+2s: POST event {eventType: COMPLETE, runId: abc-123, job: cdc.flush_orders,
                  inputs: [mysql.orders],
                  outputs: [postgres.raw_orders],
                  run.facets.stats.rowsProcessed: 1000}
      → Marquez update run (completed), create edges:
         job.inputs ← mysql.orders
         job.outputs → postgres.raw_orders
```

**Key**: cần CẢ 2 events với cùng `runId`. Chỉ COMPLETE → Marquez vẫn record
edges nhưng run state lưu lẫn lộn.

### 3.3 Edges (lineage graph topology)

```
                       gdpr.forget_cascade  (JOB)
                       /     │      │
                    inputs   │   outputs
                      │      │      │
              mysql.users    │  mysql.users
                             │  postgres.raw_users
                             │
                    (run facets: ticketId, userId, affectedRows)
```

Edge logic:
- `input dataset → job` (job consumed dataset)
- `job → output dataset` (job produced dataset)

Connected qua chains: dataset A → job X → dataset B → job Y → dataset C.

### 3.4 Facets — custom metadata

```python
facets = {
    "gdpr": {
        "_producer": "shopvn-gdpr-service",
        "_schemaURL": "https://openlineage.io/spec/facets/1-0-0/CustomFacet.json",
        "ticketId": "gdpr-c139ba899151",
        "userId": 350,
        "affectedRows": {"mysql.users": 1, "postgres.raw_users": 1},
    }
}
```

Custom facets cho phép gắn business context. Marquez UI render tự động.
Useful cho audit (DPO query: "show all GDPR forget runs trong tháng 6").

## 4. Producers detail

### 4.1 CDC Consumer emit

**Trigger**: mỗi lần `flush_batch()` chạy trong `cdc_consumer_mysql.py`.

**Code path**:
```
[CDC consumer chạy trong Airflow container]
    │
    ▼
flush_batch(topic):
    execute_batch(cur, sql, batches[topic])
    conn.commit()
    print(f"flushed {n_rows} rows")
    │
    ▼
    try:
        sys.path.insert(0, '/opt/airflow')
        from tools.lineage.emit_cdc import emit_cdc_flush
        emit_cdc_flush(topic, n_rows, batch_id=f"batch-{ts}")
    except: pass  # silent
        │
        ▼
        emit_cdc_flush() → emit_pair() → 2 POST events START + COMPLETE
                                       → Marquez:5000/api/v1/lineage
```

**Output trong Marquez**:
- Namespace `cdc`, job `cdc.flush_orders`/`cdc.flush_users`/`cdc.flush_products`
- Input: `mysql:shopvn_app.<table>`
- Output: `postgres:warehouse.raw.raw_<table>`
- Facets: `stats.rowsProcessed`

**Mất bao lâu**: ~50ms/event (2 POST × ~25ms mỗi POST). Best-effort qua
try/except — không block CDC flush.

### 4.2 GDPR Service emit

**Trigger**: cuối `execute_forget_cascade()` sau khi notify Telegram.

**Code path** (`services/gdpr_service/app.py:emit_gdpr_lineage()`):
```python
payload_start = {
    "eventType": "START",
    "run": {"runId": str(uuid.uuid4())},
    "job": {"namespace": "gdpr", "name": "gdpr.forget_cascade"},
    "inputs": [{"namespace": "mysql", "name": "shopvn_app.users"}],
    "outputs": [],
}
run_id = payload_start["run"]["runId"]
payload_complete = {
    "eventType": "COMPLETE",
    "run": {
        "runId": run_id,
        "facets": {
            "gdpr": {
                "ticketId": ticket_id,
                "userId": user_id,
                "affectedRows": affected,  # {mysql.users: 1, postgres.raw_users: 1}
            }
        },
    },
    "job": {"namespace": "gdpr", "name": "gdpr.forget_cascade"},
    "inputs": [{"namespace": "mysql", "name": "shopvn_app.users"}],
    "outputs": [
        {"namespace": "mysql", "name": "shopvn_app.users"},      # self-loop (in-place anonymize)
        {"namespace": "postgres", "name": "warehouse.raw.raw_users"},
    ],
}
async with httpx.AsyncClient() as client:
    for p in (payload_start, payload_complete):
        await client.post(f"{MARQUEZ_URL}/api/v1/lineage", json=p)
```

**Đặc biệt**: input = output cùng dataset → self-loop edge. Mô phỏng đúng
ngữ nghĩa "anonymize in-place" (read user → modify same user).

**Custom facet `gdpr`**: cho phép DPO query "show all forget events affecting
table X" qua Marquez API.

### 4.3 Airflow OpenLineage Plugin

**Đã config sẵn** trong `docker-compose.yml`:
```yaml
AIRFLOW__OPENLINEAGE__TRANSPORT: '{"type":"http","url":"http://marquez:5000",...}'
AIRFLOW__OPENLINEAGE__NAMESPACE: 'shopvn-airflow'
```

Plugin tự extract:
- BashOperator running dbt → emit job `dbt_run_staging`, `dbt_test_marts`
- PostgresOperator → infer reads/writes
- PythonOperator → not auto (cần manual emit)

**Result**: 13 jobs trong namespace `shopvn-airflow` với edges từ operator extractor:
- `etl_daily_orders.cdc_replicate_to_warehouse`: inputs từ kafka/mysql, outputs raw tables
- `etl_daily_orders.dbt_run_staging`: inputs raw, outputs staging
- `etl_daily_orders.dbt_run_marts`: inputs staging, outputs marts

**Limitation**: dbt-internal lineage (model A select_from model B) KHÔNG hiện
ở mức column. Chỉ task-level. Để fix cần `dbt-ol` wrapper (out of scope).

## 5. Consumers detail

### 5.1 DataOps Bot /lineage command

**User flow**:
```
User: /lineage raw_users
  ↓
Bot: handle_lineage(chat_id="raw_users")
  ↓
Auto-detect namespace + dataset name:
  starts_with raw_   → namespace=postgres, name=warehouse.raw.raw_users
  starts_with stg_   → namespace=postgres, name=warehouse.staging.<name>
  starts_with dim_/fct_ → namespace=postgres, name=warehouse.marts.<name>
  has ":"            → split as namespace:name
  ↓
GET http://marquez:5000/api/v1/lineage
   ?nodeId=dataset:postgres:warehouse.raw.raw_users&depth=3
  ↓
Parse graph nodes:
  for nodes[target_id].inEdges  → upstream list
  for nodes[target_id].outEdges → downstream list
  ↓
Format Telegram reply:
  🔗 Lineage: postgres:warehouse.raw.raw_users

  ⬅️ Upstream:
    • gdpr.forget_cascade
    • etl_daily_orders.cdc_replicate_to_warehouse

  ➡️ Downstream:
    • etl_daily_orders.dbt_run_staging
    • etl_daily_orders.ge_validate

  📊 Mở Marquez UI
```

### 5.2 Compliance UI /lineage page

**Routes**: `GET /lineage?table=raw_users`

**Logic**:
```python
@app.get("/lineage")
async def lineage_page(request, table: str):
    # Auto-detect namespace + name (same logic as bot)
    namespace, name = _detect(table)

    # Query Marquez
    r = await client.get(f"{marquez_url}/api/v1/lineage",
                          params={"nodeId": f"dataset:{namespace}:{name}", "depth": 3})

    # Parse graph
    upstream, downstream = _extract_edges(r.json(), target_id)

    # Render template
    return templates.TemplateResponse("lineage.html", {
        "table": table, "namespace": namespace, "name": name,
        "upstream": upstream, "downstream": downstream,
        "marquez_url": "http://localhost:3000",
    })
```

**Template** ([lineage.html](../../services/compliance_ui/templates/lineage.html)):
- Form ở top cho user nhập table
- Card "Target Dataset" với link tới Marquez visual UI
- Grid 2 columns: Upstream | Downstream
- Common datasets table (quick links)

## 6. End-to-end demo scenarios

### Scenario A — DPO impact analysis sau GDPR forget

```
1. User 4521 request quyền xoá (Art. 16 BVDLCN)
   ↓
2. POST gdpr-service /gdpr/forget-request
   ↓
3. Cascade chạy: MySQL UPDATE, Postgres UPDATE
   ↓
4. emit_gdpr_lineage() emit 2 events tới Marquez
   ↓
5. Marquez record:
      job: gdpr:gdpr.forget_cascade
        inputs:  [mysql:shopvn_app.users]
        outputs: [mysql:shopvn_app.users, postgres:warehouse.raw.raw_users]
        run.facets.gdpr: {ticketId, userId=4521, affectedRows}
   ↓
6. DPO mở http://localhost:8093/lineage?table=raw_users
   → Thấy gdpr.forget_cascade trong Upstream
   → Thấy dbt_run_staging, ge_validate trong Downstream
   → Click "Mở Marquez UI" → visual graph hiển thị full path
   ↓
7. DPO impact analysis: "User 4521 đã xoá. Downstream marts (dim_users, fct_revenue)
   cần refresh để remove cached PII references."
```

### Scenario B — Engineer query upstream of bad data

```
1. Analyst báo: "fct_revenue.amount_vnd ngày 19/06 không khớp dashboard"
   ↓
2. Engineer Telegram bot: /lineage fct_revenue
   ↓
3. Bot reply:
      ⬅️ Upstream: dbt_run_marts, stg_orders, fct_orders
      ➡️ Downstream: (none, terminal mart)
   ↓
4. /lineage fct_orders
      ⬅️ Upstream: dbt_run_staging, stg_orders
      ➡️ Downstream: dbt_run_marts, fct_revenue
   ↓
5. /lineage stg_orders
      ⬅️ Upstream: dbt_run_staging, raw_orders
      ➡️ Downstream: fct_orders
   ↓
6. /lineage raw_orders
      ⬅️ Upstream: cdc.flush_orders, etl_daily_orders.cdc_replicate
      ➡️ Downstream: dbt_run_staging
   ↓
7. Engineer: "CDC flush_orders run last successful at 06:00, nhưng có 1 chaos
   experiment kafka_pause_consumer chạy 06:15. Có thể missing batches."
   → Re-run chaos audit + replay CDC events
```

### Scenario C — Column-level impact (when dbt-ol added)

```
1. Backend proposes ALTER TABLE users DROP COLUMN dob
   ↓
2. CI check: /lineage chain on column users.dob
   → Marquez column-level facet shows: users.dob → stg_users.dob → dim_users.dob
   → fct_revenue uses dim_users.dob via "age_group" derived column
   ↓
3. PR blocked: "Dropping users.dob breaks fct_revenue.age_group calculation"
   ↓
4. Backend updates contract: deprecate dob → bump version 1.2.0
   ↓
5. Migration plan auto-generated từ lineage graph: dim_users + fct_revenue
   cần update Y dòng dbt SQL
```

(Note: column-level lineage chưa implement — out of scope nhưng infrastructure
sẵn để extend qua dbt-ol).

## 7. Failure modes & graceful degradation

| Failure | Behavior | Recovery |
|---|---|---|
| Marquez container down | All `emit_*` calls fail silently (try/except). CDC/GDPR vẫn complete | `docker compose up -d marquez` — re-emit by re-running tasks |
| Marquez slow (>3s) | httpx timeout, log warning, không block business logic | Tune timeout in client.py |
| Wrong namespace string | Event accepted nhưng dataset hiện trong wrong namespace | Đổi namespace, re-emit |
| Missing `runId` cho COMPLETE | Marquez vẫn record nhưng không link với START | Always pass `runId` từ START |
| Bot query unknown dataset | Marquez 200 with empty graph → bot reply "(none)" | Verify dataset id exists via `make lineage-namespaces` |
| UI HTTP 500 | Marquez unreachable hoặc Python error | Check compliance-ui logs, restart |
| dbt models không hiện | Airflow OL extract task-level only, không model-level | Install dbt-ol wrapper (out of scope) |
| Lineage events accumulate | Marquez DB tăng size | Future: retention DAG xóa runs > 90 ngày |

## 8. Debugging cheatsheet

```bash
# Verify Marquez health
curl http://localhost:5000/api/v1/namespaces | jq .namespaces

# List all jobs trong 1 namespace
curl http://localhost:5000/api/v1/namespaces/cdc/jobs | jq

# Inspect 1 specific job
curl http://localhost:5000/api/v1/namespaces/gdpr/jobs/gdpr.forget_cascade | jq

# Get lineage cho 1 dataset (depth 3)
make lineage-graph TABLE=raw_orders

# CDC + GDPR jobs
make lineage-cdc-jobs
make lineage-gdpr-jobs

# All namespaces
make lineage-namespaces

# Test emit manually
docker exec shopvn-gdpr-service python -c "
import asyncio
import sys; sys.path.insert(0, '/app')
from app import emit_gdpr_lineage
asyncio.run(emit_gdpr_lineage('test-ticket', 999, {'test': 1}))
print('emitted')
"

# Verify recent runs
curl 'http://localhost:5000/api/v1/namespaces/gdpr/jobs/gdpr.forget_cascade/runs?limit=5' | jq

# Check Marquez container logs
docker logs -f shopvn-marquez | grep -v "kafka\|debug"

# Visual UI
# http://localhost:3000

# Test bot /lineage simulate
docker exec shopvn-dataops-bot python -c "
import asyncio, sys
sys.path.insert(0, '/app')
import app
sent = []
app.send_message = lambda c,t: sent.append(t) or asyncio.sleep(0)
asyncio.run(app.handle_update({'update_id':1,'message':{'chat':{'id':1234},'text':'/lineage raw_users'}}))
print(sent[0][:500])
"

# Test UI route
curl 'http://localhost:8093/lineage?table=raw_orders' -o /tmp/page.html
grep -oE 'cdc.flush|gdpr.forget|dbt_run' /tmp/page.html | sort -u
```

## 9. Performance & cost

### 9.1 Latency overhead

| Producer | Per-emit cost | Frequency |
|---|---|---|
| CDC consumer | ~50ms (2 POSTs) | 1× per flush batch (200 rows) |
| GDPR service | ~50ms | 1× per forget request |
| Airflow OL | ~100ms | 1× per task instance |

CDC: nếu 5K rows/min, batch 200 → ~25 batches → 25 × 50ms = 1.25s/min overhead.
Acceptable.

### 9.2 Marquez storage growth

```
Per event:
  - JSON body ~1.5 KB
  - Indexed in 2-3 tables (job_versions, runs, edges)
  - Total ~4 KB DB storage

Volume estimate:
  CDC emit:    25/min × 60 × 24 = 36,000 events/day
  GDPR emit:   ~10/day (assumption: 5 user requests × 2 events)
  Airflow OL:  ~50/day (13 jobs × 4 tasks × 1 run/day)

Daily growth: ~36,060 events × 4 KB ≈ 144 MB/day
Monthly:      ~4.3 GB

→ Need retention policy nếu >90 ngày (out of scope).
```

### 9.3 Query latency

| Query | Latency | Use case |
|---|---|---|
| `GET /namespaces` | <50ms | List view |
| `GET /lineage?nodeId=X&depth=3` | 100-300ms | Bot/UI lineage |
| `GET /lineage?nodeId=X&depth=10` | 500ms+ | Full graph traversal |
| Visual UI render | 1-2s | DPO browse |

Bot/UI dùng depth=3 → fast enough.

## 10. Extension guide

### 10.1 Thêm 1 producer mới

```python
# vd: services/dbt_runner/app.py (giả sử có service riêng)
import httpx
from datetime import datetime, timezone
import uuid

async def emit_dbt_model_run(model_name: str, upstream_models: list,
                              row_count: int, success: bool):
    run_id = str(uuid.uuid4())
    base = {
        "producer": "shopvn-dbt-runner",
        "schemaURL": "https://openlineage.io/spec/1-0-5/OpenLineage.json",
        "job": {"namespace": "dbt", "name": f"dbt.{model_name}"},
        "inputs":  [{"namespace": "postgres", "name": f"warehouse.staging.{m}"}
                    for m in upstream_models],
        "outputs": [{"namespace": "postgres", "name": f"warehouse.marts.{model_name}"}],
    }
    start = {**base, "eventType": "START", "eventTime": datetime.now(timezone.utc).isoformat(),
             "run": {"runId": run_id}}
    complete = {**base, "eventType": "COMPLETE" if success else "FAIL",
                "eventTime": datetime.now(timezone.utc).isoformat(),
                "run": {"runId": run_id,
                        "facets": {"stats": {"rowCount": row_count}}}}
    async with httpx.AsyncClient() as client:
        for p in (start, complete):
            await client.post("http://marquez:5000/api/v1/lineage", json=p)
```

### 10.2 Thêm column-level lineage

OpenLineage spec hỗ trợ `columnLineage` facet:
```python
"outputs": [{
    "namespace": "postgres",
    "name": "warehouse.marts.fct_revenue",
    "facets": {
        "columnLineage": {
            "_producer": "...",
            "_schemaURL": "https://openlineage.io/spec/facets/1-0-0/ColumnLineageFacet.json",
            "fields": {
                "amount_vnd": {
                    "inputFields": [
                        {"namespace": "postgres", "name": "warehouse.staging.stg_orders",
                         "field": "amount"},
                        {"namespace": "postgres", "name": "warehouse.marts.dim_currency",
                         "field": "rate"}
                    ]
                }
            }
        }
    }
}]
```

→ Marquez UI hiển thị column-level graph. Hot trong governance audits.

### 10.3 Add dbt-ol wrapper (defer to later sprint)

```bash
# In Airflow container:
pip install openlineage-dbt==1.7.0

# Wrapper script dbt/dbt-ol-run.sh:
#!/bin/bash
dbt-ol run "$@"
# OR explicit:
# dbt-ol parse → emit STARTs
# dbt run --target prod
# dbt-ol parse → emit COMPLETEs với SQL parsing

# Update etl_daily_orders.py task:
dbt_run = BashOperator(
    bash_command='cd /usr/app && /usr/app/dbt-ol-run.sh --select staging'
)
```

Sau khi wire xong: Marquez có namespace `dbt` với jobs cho từng model + column
edges từ SQL parsing.

### 10.4 GDPR impact prediction qua lineage

Future feature:
```python
# POST /gdpr/predict-impact {user_id: 4521}
# → Query Marquez: all downstream datasets từ mysql.users
# → Return list datasets cần refresh sau forget
# → Auto-trigger dbt refresh tasks cho affected marts only

GET /api/v1/lineage?nodeId=dataset:mysql:shopvn_app.users&depth=10
  → Trả về:
    raw_users, stg_users, dim_users, fct_orders, fct_revenue
  → Schedule: dbt refresh chỉ những models này (không full rebuild)
```

### 10.5 Lineage-aware test prioritization

```
PR thay đổi raw_orders schema
  → Lineage: raw_orders → stg_orders → fct_orders → fct_revenue
  → CI chỉ run dbt test cho models này (skip stg_users, dim_users)
  → Pipeline time giảm 60%
```

---

**Tổng kết**: ~330 LOC code (client + 3 producers + 2 consumers). 4 lineage
producers (CDC + GDPR + Airflow OL + dbt potential). 2 consumers (Bot + UI).
Marquez có 5 namespaces, 26+ datasets, 13+ jobs với edges đầy đủ.

End-to-end: 1 GDPR forget request → emit 2 events → Marquez record →
Bot/UI/Marquez UI query → DPO impact analysis trong 30 giây.

Mở [http://localhost:3000](http://localhost:3000) → search "raw_users" →
visual graph hiển thị mysql → CDC → warehouse → marts.
