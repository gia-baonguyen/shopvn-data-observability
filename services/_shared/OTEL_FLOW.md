# OpenTelemetry Distributed Tracing — Luồng hoạt động chi tiết

Tài liệu này giải thích end-to-end OpenTelemetry tracing trong ShopVN: từ 1
HTTP request đi qua nhiều services tới khi spans hiển thị thành 1 trace duy
nhất trong Jaeger UI. Dùng để:

- **Onboard người mới** hiểu tracing concepts (span, trace, propagation)
- **Debug** khi traces bị fragmented (không link nhau)
- **Demo cho interviewer** với deep-dive về W3C trace context
- **Mở rộng** instrument 1 service mới hoặc thêm manual spans

Pattern theo [services/dataops_bot/FLOW.md](../dataops_bot/FLOW.md) +
[governance/FLOW.md](../../governance/FLOW.md).

## 1. Kiến trúc tổng quát

```
┌──────────────────────────────────────────────────────────────────────┐
│                  USERS / CLIENTS / GITHUB ACTION                      │
└──────────────────────────────────────────────┬───────────────────────┘
                                               │ HTTP request
              ┌────────────────────────────────┼────────────────┐
              ▼                                ▼                ▼
┌──────────────────────┐   ┌──────────────────────┐   ┌──────────────────┐
│ contract-registry    │   │ gdpr-service         │   │ compliance-ui    │
│ :8089                │   │ :8094                │   │ :8093            │
│ - FastAPI            │   │ - FastAPI            │   │ - FastAPI        │
│ - YAML loader        │   │ - asyncpg + pymysql  │   │ - asyncpg        │
└──────────────────────┘   └──────────┬───────────┘   └──────────────────┘
                                      │ outbound HTTP (httpx)
                                      ▼ with W3C traceparent header
                             ┌──────────────────────┐
                             │ telegram-bridge      │
                             │ :8088                │
                             │ - FastAPI + httpx    │
                             └──────────┬───────────┘
                                        │ outbound to api.telegram.org
                                        ▼
                             ┌──────────────────────┐
                             │ dataops-bot          │
                             │ :8090                │
                             │ - FastAPI + Gemini   │
                             └──────────────────────┘

Mọi service có shared module: services/_shared/otel_init.py
Mỗi service:
  1. Gọi init_tracing(service_name)  → setup OTLP exporter
  2. Gọi instrument_fastapi(app)     → auto-instrument HTTP server
  3. Auto-instrument: httpx, asyncpg, pymysql (nếu installed)

Spans đẩy qua OTLP HTTP tới Jaeger:
                ▲
                │ POST http://jaeger:4318/v1/traces
                │ (batched mỗi 5s)
                │
┌───────────────┴──────────────────────────────────────────┐
│        JAEGER ALL-IN-ONE  (jaegertracing/all-in-one)     │
│        :4317 OTLP gRPC                                   │
│        :4318 OTLP HTTP (đang dùng)                       │
│        :16686 UI                                          │
│                                                          │
│  ┌─────────────────────────────────────────────────────┐ │
│  │ In-memory trace storage (giữ ~50K spans)            │ │
│  │ Query API + UI                                       │ │
│  └─────────────────────────────────────────────────────┘ │
└──────────────────────────────────────────────────────────┘
                                ▲
                                │ User mở browser
                                ▼
                       http://localhost:16686
                       Search → service → trace → timeline
```

## 2. Component breakdown

| # | File | LOC | Vai trò |
|---|---|---|---|
| 1 | [services/_shared/otel_init.py](otel_init.py) | ~120 | Master init module — copy vào mỗi service |
| 2 | [services/_shared/otel_requirements.txt](otel_requirements.txt) | ~10 | Danh sách OTel pip packages |
| 3 | services/{gdpr,compliance,dataops,contract,telegram}/**otel_init.py** | (copies) | Per-service duplicates (Docker build context isolation) |
| 4 | docker-compose.yml `jaeger` service | ~13 | Jaeger all-in-one container |
| 5 | Each service Dockerfile | +1 line | COPY otel_init.py |
| 6 | Each service requirements.txt | +5-7 lines | OTel pip deps |
| 7 | Each service app.py | +3 lines | import + init_tracing + instrument_fastapi |

**Tổng changes**: ~80 LOC + 1 container. Setup minimal.

### OTel packages dùng

```
opentelemetry-api                       # Core API (tracer, span)
opentelemetry-sdk                       # Default SDK implementation
opentelemetry-exporter-otlp-proto-http  # OTLP HTTP exporter (cho Jaeger)
opentelemetry-instrumentation-fastapi   # Auto-instrument FastAPI server
opentelemetry-instrumentation-httpx     # Auto-instrument outbound httpx
opentelemetry-instrumentation-asyncpg   # Auto-instrument Postgres queries
opentelemetry-instrumentation-pymysql   # Auto-instrument MySQL queries
```

**Note**: KHÔNG dùng gRPC exporter để giảm dependency size — HTTP đủ cho project demo.

## 3. OTel concepts giải thích

### 3.1 Trace, Span, Context

```
Trace ID  = 32 hex chars (128-bit), 1 trace cho 1 request flow đầy đủ
Span ID   = 16 hex chars (64-bit), 1 span cho 1 operation
Parent ID = Span ID của parent → tạo tree structure

Trace 7448d1e1ae680ebe96974bbab1d05582
├── Span A (root)             spanID=abc123  parent=-
│   ├── Span B (child)        spanID=def456  parent=abc123
│   │   └── Span C (grandkid) spanID=ghi789  parent=def456
│   └── Span D (sibling)      spanID=jkl012  parent=abc123
```

Mỗi span có:
- **operationName**: tên (`POST /gdpr/forget-request`, `mysql.anonymize_user`)
- **startTime + duration**: cho timeline
- **tags/attributes**: key-value (`http.method=POST`, `db.system=mysql`)
- **status**: OK/ERROR
- **references**: link tới parent

### 3.2 Context propagation (W3C Trace Context)

Khi service A gọi service B qua HTTP, A inject **HTTP header `traceparent`**
chứa trace_id + span_id để B kế thừa context:

```
traceparent: 00-7448d1e1ae680ebe96974bbab1d05582-d92e3a7b1c4f9a2e-01
             │  │                                  │                 │
             │  │                                  │                 └ trace flags (01=sampled)
             │  │                                  └ parent span ID (16 hex)
             │  └ trace ID (32 hex)
             └ version (00)
```

B đọc header này → set parent_span_id cho span của mình → span của B nằm trong
cùng trace tree của A.

**ShopVN dùng**: `opentelemetry-api.propagate.inject(headers)` (gdpr-service)
và auto-extract qua `FastAPIInstrumentor` (telegram-bridge).

### 3.3 Auto-instrumentation vs Manual spans

**Auto-instrumentation**: thêm 1 dòng → mọi HTTP request, DB query tự động
có span. Pattern:

```python
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
FastAPIInstrumentor.instrument_app(app)
```

→ Mọi `@app.get(...)` handler tự có span tên `<METHOD> <ROUTE>`.

**Manual spans**: thêm context cho logic nghiệp vụ.

```python
from opentelemetry import trace
tracer = trace.get_tracer("gdpr_cascade")

with tracer.start_as_current_span("mysql.anonymize_user") as span:
    span.set_attribute("user_id", user_id)
    span.set_attribute("db.rows_affected", cur.rowcount)
    # actual SQL here
```

→ Span "mysql.anonymize_user" sẽ là parent của span SQL UPDATE (do
pymysql auto-instrument tạo).

## 4. Layer-by-layer per service

### 4.1 gdpr-service — Manual + auto, 4 cascade steps

**Init pattern** ([services/gdpr_service/app.py](../gdpr_service/app.py)):
```python
from otel_init import init_tracing, instrument_fastapi

init_tracing("shopvn-gdpr-service")
app = FastAPI(...)
instrument_fastapi(app)
```

**Manual instrumentation** trong `execute_forget_cascade()`:
```python
async def execute_forget_cascade(ticket_id, user_id):
    from opentelemetry import trace
    tracer = trace.get_tracer("gdpr_cascade")

    with tracer.start_as_current_span("gdpr.forget_cascade") as root_span:
        root_span.set_attribute("ticket_id", ticket_id)
        root_span.set_attribute("user_id", user_id)

        with tracer.start_as_current_span("mysql.anonymize_user") as span:
            span.set_attribute("db.system", "mysql")
            # ...

        with tracer.start_as_current_span("postgres.anonymize_warehouse"):
            # ...

        with tracer.start_as_current_span("postgres.mark_complete"):
            # ...

        with tracer.start_as_current_span("telegram.notify_completion"):
            # ...
```

**Cross-service propagation** trong `notify_telegram()`:
```python
async def notify_telegram(text: str):
    headers = {}
    from opentelemetry.propagate import inject
    inject(headers)  # adds 'traceparent' + 'tracestate'
    async with httpx.AsyncClient(timeout=5.0) as client:
        await client.post(
            f"{TELEGRAM_BRIDGE_URL}/custom",
            json={"text": text},
            headers=headers,   # ← propagation header
        )
```

**Why explicit inject?**: `HTTPXClientInstrumentor.instrument()` không hoạt
động trên các `AsyncClient` instance trong project này (có thể do httpx
version compat). Manual inject đảm bảo W3C header được gửi đi.

### 4.2 telegram-bridge — Pure auto

```python
from otel_init import init_tracing, instrument_fastapi

init_tracing("shopvn-telegram-bridge")
app = FastAPI(...)
instrument_fastapi(app)
```

Không cần manual spans. FastAPI auto-instrument tự tạo span cho:
- `POST /custom` (incoming request, kế thừa traceparent từ gdpr-service)
- httpx outbound POST tới `api.telegram.org` (sub-span)

### 4.3 dataops-bot — FastAPI + manual spans (future)

Tương tự telegram-bridge. Hiện tại chỉ auto-instrument. Future: add manual
spans cho `/diagnose` flow (match runbook → Gemini call) để xem latency
breakdown.

### 4.4 compliance-ui — Auto-instrument asyncpg

Tự động có span cho mỗi query Postgres (vd: `SELECT FROM audit.access_log`).
Khi user mở dashboard → trace hiển thị mọi query backend chạy.

### 4.5 contract-registry — Auto-instrument FastAPI

Đơn giản nhất. Code mount via volume nên Dockerfile cài pip packages trực
tiếp (không qua requirements.txt).

## 5. End-to-end scenarios

### Scenario A — Full GDPR forget cascade trace

```
1. Client gọi POST /gdpr/forget-request {"user_id": 300, ...}
   → gdpr-service tạo trace_id mới (vd: 7448d1e1...)
   → FastAPI auto-instrument tạo span "POST /gdpr/forget-request"

2. Endpoint validate user qua MySQL
   → pymysql auto-instrument tạo span "SELECT" (child của handler span)

3. Endpoint INSERT ticket vào audit.gdpr_log
   → asyncpg auto-instrument tạo span "INSERT"

4. Return 202 + spawn BackgroundTask

5. BackgroundTask chạy execute_forget_cascade()
   → Manual span "gdpr.forget_cascade" (root cho cascade)
   → Trong span này: 4 child spans cho 4 steps
       a. mysql.anonymize_user      → pymysql auto UPDATE span (grandchild)
       b. postgres.anonymize_warehouse → asyncpg auto UPDATE span
       c. postgres.mark_complete       → asyncpg auto UPDATE span
       d. telegram.notify_completion   → httpx outbound POST span
          → header injected with traceparent của trace 7448d1e1...
          → telegram-bridge nhận request
              → FastAPI auto-instrument extract traceparent
              → Tạo span "POST /custom" với parent_id từ traceparent
              → Span này KẾ THỪA trace_id 7448d1e1... ⭐ CROSS-SERVICE LINK
              → httpx tới api.telegram.org → outbound span (grandchild)

6. Mở Jaeger UI → search trace 7448d1e1...
   → Thấy 22 spans across 2 services trong 1 timeline
```

**Latency breakdown nhìn ngay**:
- gdpr.forget_cascade: 880ms
  - mysql.anonymize_user: 9ms (1%)
  - postgres.anonymize_warehouse: 5ms (0.5%)
  - postgres.mark_complete: 4ms (0.5%)
  - telegram.notify_completion: 836ms (**95%**) ← bottleneck
    - POST to telegram-bridge: 829ms
      - POST /custom processing: 819ms
        - POST to api.telegram.org: 809ms ← **real bottleneck**

→ Insight: Telegram outbound chiếm 92% latency. Nếu cần optimize, đây là
chỗ cần fix (cache, async fire-and-forget, hoặc skip notify ở non-prod).

### Scenario B — Dashboard slow query investigation

```
DPO báo: "Compliance dashboard load chậm mỗi sáng"

1. Mở Jaeger UI → service: shopvn-compliance-ui
2. Filter: minDuration > 2s, last 1 hour
3. Tìm thấy trace HTTP GET / latency 3.2s
4. Drill in → thấy span tree:
   GET / (3200ms)
     ├─ get_compliance_score (1100ms)
     │    └─ 6× SELECT spans (180ms each)
     ├─ get_policy_violations (200ms)
     ├─ get_gdpr_tickets (1800ms)  ← bottleneck
     │    └─ SELECT FROM audit.gdpr_log (1750ms)
     └─ get_recent_access (100ms)

→ Insight: gdpr_log query chậm. Check: missing index? table too big?
   docker exec ... psql -c "EXPLAIN ANALYZE SELECT ... FROM audit.gdpr_log"
```

## 6. Cross-service propagation deep dive

### Vấn đề khi development gặp

Lần đầu test: gdpr-service trace có 10 spans nhưng telegram-bridge có
trace_id KHÁC. Cross-service link KHÔNG hoạt động.

### Root cause #1: FastAPIInstrumentor excluded_urls regex

**Code lỗi** (initial):
```python
FastAPIInstrumentor.instrument_app(app, excluded_urls="/health,/")
```

→ `excluded_urls` dùng regex matching. Pattern `/` match **mọi URL** vì
mọi path bắt đầu bằng `/`. Tất cả endpoints bị skip instrumentation.

**Fix**:
```python
FastAPIInstrumentor.instrument_app(app, excluded_urls="/health$")
```

→ Anchor `$` → chỉ match exact `/health`, mọi URL khác được instrument
bình thường.

### Root cause #2: HTTPXClientInstrumentor không patch global

`HTTPXClientInstrumentor().instrument()` chạy thành công không error, nhưng
`httpx.AsyncClient()` instances tạo sau đó vẫn KHÔNG có hooks (bug version
compat hoặc httpx 0.26 changed API).

**Fix**: explicit context injection trong code business:
```python
from opentelemetry.propagate import inject

headers = {}
inject(headers)  # adds traceparent
async with httpx.AsyncClient() as client:
    await client.post(url, headers=headers)
```

→ `inject()` đọc current active span context, format thành W3C traceparent
header. Server-side `FastAPIInstrumentor` tự `extract()` header này.

### Verify propagation works

```bash
# Send manual traceparent header
TRACE_ID="aabbccddeeff00112233445566778899"
curl -X POST http://localhost:8088/custom \
  -H "traceparent: 00-$TRACE_ID-aabbccddeeff0011-01" \
  -d '{"text": "test"}'

# Check Jaeger có trace với ID đó
curl http://localhost:16686/api/traces/$TRACE_ID
# Phải thấy span "POST /custom" trong shopvn-telegram-bridge
```

## 7. Failure modes & graceful degradation

| Failure | Behavior | Recovery |
|---|---|---|
| Jaeger container down | Services log warning "trace export failed", continue serving | `docker compose up -d jaeger` — spans buffered tới 5s sẽ resend |
| OTel package import fail | `init_tracing()` log warning, return None. App vẫn chạy bình thường. | `docker compose build --no-cache <service>` |
| OTLP endpoint sai | `BatchSpanProcessor` log error mỗi 5s | Verify `OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger:4318` |
| `OTEL_ENABLED=false` | Init skip, traces không export. App chạy như cũ. | `unset OTEL_ENABLED` hoặc đặt =true |
| Spans bị drop (queue full) | BatchSpanProcessor drop oldest, log warning | Tăng `BatchSpanProcessor(max_queue_size=...)` |
| Trace bị fragmented (broken parent) | 2 traces riêng thay vì 1 | Verify `inject(headers)` ở client + auto-instrument ở server |
| Latency overhead | ~1-5ms per span (acceptable cho < 100 spans/req) | Sampling: chỉ export 10% traces (chưa implement) |

## 8. Debugging cheatsheet

```bash
# Jaeger health
curl http://localhost:16686/api/services
# Phải list services có spans gần đây

# Services đang export (last 5min)
make otel-services

# Trigger demo trace (GDPR forget)
make otel-demo
# Output: "View trace tại: http://localhost:16686/search?service=..."

# Container OTel init log
docker logs shopvn-gdpr-service 2>&1 | grep -i otel
# Expect: "OTEL initialized: service=shopvn-gdpr-service endpoint=http://jaeger:4318"

# Check env vars passed
docker exec shopvn-gdpr-service env | grep OTEL

# Query Jaeger API trực tiếp
curl -s "http://localhost:16686/api/traces?service=shopvn-gdpr-service&limit=5" | jq '.data[].traceID'

# Pull 1 trace cụ thể
TRACE_ID=7448d1e1ae680ebe96974bbab1d05582
curl -s "http://localhost:16686/api/traces/$TRACE_ID" | jq '.data[0].spans | length'

# Test propagation
curl -X POST http://localhost:8094/gdpr/forget-request \
  -H "Content-Type: application/json" \
  -H "traceparent: 00-aabbccddeeff00112233445566778899-aabbccddeeff0011-01" \
  -d '{"user_id":1,"requested_by":"test","reason":"propagation test"}'
# Check: trace aabbccddeeff... có spans từ cả 2 services

# Restart tất cả instrumented services
make otel-restart-all

# Verify httpx instrumentation đã apply
docker exec shopvn-gdpr-service python -c "
import httpx
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
print('instrumented:', HTTPXClientInstrumentor().is_instrumented_by_opentelemetry)
"
```

## 9. Performance & sampling

### Overhead hiện tại

Per-span cost (uninstrumented vs instrumented):
- FastAPI handler: +1-2ms (auto-instrument span creation)
- DB query (asyncpg/pymysql): +0.2ms per query
- httpx outbound: +0.5ms per call
- Memory: ~150 bytes per span × queue size

ShopVN demo workload (~50 spans/request) → 5-10ms total overhead. Acceptable
cho development. Production cần xem lại.

### Sampling strategies (chưa implement, ý tưởng cho future)

```python
# Always-on (current)
TracerProvider(resource=resource)

# Probability sampling: 10% requests
from opentelemetry.sdk.trace.sampling import TraceIdRatioBased
TracerProvider(resource=resource, sampler=TraceIdRatioBased(0.1))

# Parent-based: nếu parent sampled, sample. Else 10%.
from opentelemetry.sdk.trace.sampling import ParentBased
sampler = ParentBased(root=TraceIdRatioBased(0.1))

# Tail-based (advanced): chỉ keep traces có error / latency > threshold
# Cần Collector + special processor.
```

### Cost ở scale

Free Jaeger in-memory: ~50K spans, lost on restart. Production:
- **Jaeger + Cassandra/Elasticsearch**: persistent, expensive
- **Tempo + S3**: cheap, integrate Grafana
- **Datadog APM**: managed, $$$
- **Honeycomb**: managed, great UX

## 10. Extension guide

### Thêm 1 service mới vào tracing

```
1. Tạo services/my_new_service/Dockerfile + app.py + requirements.txt

2. Copy otel_init.py:
   cp services/_shared/otel_init.py services/my_new_service/

3. Thêm OTel deps vào requirements.txt (copy từ services/_shared/otel_requirements.txt)

4. Update Dockerfile để COPY otel_init.py:
   COPY app.py otel_init.py ./

5. Trong app.py:
   from otel_init import init_tracing, instrument_fastapi
   init_tracing("shopvn-my-new-service")
   app = FastAPI(...)
   instrument_fastapi(app)

6. Update docker-compose.yml: thêm env vars:
   environment:
     OTEL_EXPORTER_OTLP_ENDPOINT: http://jaeger:4318
     OTEL_SERVICE_NAME: shopvn-my-new-service

7. docker compose up -d --build my-new-service

8. Trigger 1 request → verify hiện trong make otel-services
```

### Thêm manual span cho business logic

```python
from opentelemetry import trace
tracer = trace.get_tracer(__name__)

# Pattern 1: context manager
with tracer.start_as_current_span("my_operation") as span:
    span.set_attribute("user_id", user_id)
    span.set_attribute("operation_type", "batch")
    # do work
    span.set_attribute("rows_processed", count)

# Pattern 2: decorator (cần import)
from opentelemetry.trace import SpanKind

@tracer.start_as_current_span("my_function")
def my_function(arg):
    ...

# Pattern 3: error tracking
with tracer.start_as_current_span("risky_op") as span:
    try:
        ...
    except Exception as e:
        span.record_exception(e)
        span.set_attribute("error", True)
        raise
```

### Propagate context tới service mới

```python
# Outbound (httpx)
from opentelemetry.propagate import inject
headers = {}
inject(headers)
await client.post(url, headers=headers)

# Outbound (requests)
import requests
headers = {}
inject(headers)
requests.post(url, headers=headers)

# Outbound (Kafka message)
from opentelemetry.propagate import inject
carrier = {}
inject(carrier)
# attach carrier tới message headers
producer.send("topic", value=payload, headers=list(carrier.items()))

# Inbound auto-handled bởi FastAPIInstrumentor — no code needed
```

### Switch sang collector pipeline (production)

Hiện tại Jaeger nhận trực tiếp OTLP. Production muốn thêm:
- **OpenTelemetry Collector** ở giữa cho batching/filtering/multi-backend
- Multi-backend: gửi cùng lúc tới Jaeger + Honeycomb + Datadog

```yaml
# docker-compose.yml — thêm collector
otel-collector:
  image: otel/opentelemetry-collector:0.96.0
  ports:
    - "4317"  # OTLP gRPC từ services
    - "4318"  # OTLP HTTP
  volumes:
    - ./monitoring/otel-collector-config.yaml:/etc/otel/config.yaml
  command: ["--config=/etc/otel/config.yaml"]

# Đổi services dùng:
# OTEL_EXPORTER_OTLP_ENDPOINT: http://otel-collector:4318
```

### Thêm logs correlation (next step)

OpenTelemetry hỗ trợ correlate traces ↔ logs qua trace_id trong log records.
Pattern:
```python
import logging
from opentelemetry.instrumentation.logging import LoggingInstrumentor
LoggingInstrumentor().instrument(set_logging_format=True)
# Mọi log line sẽ có trace_id, span_id auto-append
```

→ Trong Jaeger UI click span → xem logs cùng trace_id qua Loki/Elasticsearch.

---

**Tổng kết**: 5 services instrumented + Jaeger backend. 1 GDPR cascade =
22 spans cross-service. ~80 LOC custom code. Auto-instrument cover 95%
cases, manual span cho 4 cascade steps. Cross-service propagation hoạt
động qua W3C traceparent header (explicit inject vì httpx auto-instrument
không reliable).

Mở [http://localhost:16686](http://localhost:16686) → service `shopvn-gdpr-service`
→ Find Traces → click 1 trace → thấy timeline ngang + service map → debug
chỉ trong 5s thay vì grep log từng container.
