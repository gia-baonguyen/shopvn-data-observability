# Chaos Engineering Service — Luồng hoạt động chi tiết

Tài liệu giải thích end-to-end Chaos Service: từ POST /chaos/start tới fault
injection, recovery observation, audit trail, Telegram notification. Dùng để:

- **Onboard SRE/DevOps mới** hiểu chaos engineering principles + ShopVN implementation
- **Debug** khi experiment fail hoặc rollback không hoạt động
- **Demo cho interviewer** Netflix-style chaos culture (controlled failure → measure resilience)
- **Mở rộng** thêm experiment mới hoặc thay đổi safety guards

Tham khảo [services/_shared/OTEL_FLOW.md](../_shared/OTEL_FLOW.md) — chaos
experiments produce error spans hiện trực tiếp trong Jaeger.

## 1. Kiến trúc tổng quát

```
┌───────────────────────────────────────────────────────────────────────┐
│                       TRIGGERS                                         │
│                                                                        │
│  Manual:   make chaos-trigger    POST /chaos/start                    │
│  Scheduled: Airflow DAG chaos_hourly (0 * * * *)                      │
│  CI:        GitHub Action (future) → run chaos in staging             │
└──────────────────────────────┬────────────────────────────────────────┘
                               │ POST /chaos/start
                               ▼
┌───────────────────────────────────────────────────────────────────────┐
│         CHAOS SERVICE :8095 (FastAPI + asyncpg + docker CLI)          │
│                                                                        │
│  1. Validate experiment in EXPERIMENTS dict                           │
│  2. Safety check: concurrent? control flag enabled?                   │
│  3. INSERT audit.chaos_experiments (status=running)                   │
│  4. Return 202 + chaos_id                                             │
│  5. Spawn BackgroundTask:                                             │
│      a. Notify Telegram "🐒 started"                                  │
│      b. Execute experiment.inject_fn(target)                          │
│      c. Sleep duration_seconds                                        │
│      d. Execute experiment.rollback_fn(state)                         │
│      e. Query Jaeger: count error spans                               │
│      f. Query metadata.pipeline_runs: count DAG failures              │
│      g. UPDATE audit row (status=completed, observations)             │
│      h. Notify Telegram "✅ recovery in Xs"                           │
└────────┬────────────────────────────────────────────┬─────────────────┘
         │ docker exec / docker stop / docker kill   │ asyncpg
         ▼                                            ▼
┌──────────────────────┐                  ┌──────────────────────────┐
│ Target containers    │                  │ PostgreSQL warehouse     │
│  shopvn-postgres     │                  │  audit.chaos_experiments │
│  shopvn-mysql        │                  │  audit.chaos_control     │
│  shopvn-cdc-lag-...  │                  │  audit.v_chaos_recent    │
│  shopvn-data-gen...  │                  └──────────────────────────┘
└──────────────────────┘                              ▲
         ▲                                            │
         │ produces error spans / latency             │ read for Telegram report
         ▼                                            │
┌──────────────────────┐         ┌──────────────────────────────────┐
│ Jaeger :16686        │  ──────▶│ Telegram bridge :8088 → user     │
│ /api/traces?error=true        │ "🐒 started" / "✅ recovered"     │
└──────────────────────┘         └──────────────────────────────────┘
```

## 2. Component breakdown

| # | File | LOC | Vai trò |
|---|---|---|---|
| 1 | [app.py](app.py) | ~290 | FastAPI service, endpoints, BackgroundTask orchestrator |
| 2 | [experiments.py](experiments.py) | ~210 | 6 fault implementations (inject + rollback functions) |
| 3 | [otel_init.py](otel_init.py) | (shared) | OpenTelemetry init (copied từ services/_shared/) |
| 4 | [Dockerfile](Dockerfile) | ~22 | Python 3.11 + docker CLI installed |
| 5 | [requirements.txt](requirements.txt) | ~12 | FastAPI + httpx + asyncpg + OTel |
| 6 | [postgres/init/08-chaos-schema.sql](../../postgres/init/08-chaos-schema.sql) | ~80 | 2 tables + 1 view |
| 7 | [airflow/dags/chaos_hourly.py](../../airflow/dags/chaos_hourly.py) | ~120 | Hourly DAG random chaos với safety |

**Docker requirements**:
- Mount `/var/run/docker.sock` để control containers
- Install `docker-ce-cli` trong image
- Network access tới target containers (shopvn-network)

## 3. 6 Experiments deep dive

### 3.1 postgres_slow — Advisory lock blocking
**Mechanism**: Spawn background psql session chiếm `pg_advisory_lock(424242)` 60s.
Sessions khác cố lock cùng key sẽ bị wait.

**Code**: [experiments.py:postgres_slow_inject()](experiments.py)
```python
subprocess.Popen(["docker", "exec", "shopvn-postgres",
                  "psql", "-c", "SELECT pg_advisory_lock(424242); pg_sleep(60);"])
```

**Rollback**: `pg_cancel_backend()` cho session đó + `pg_advisory_unlock_all()`.

**Why advisory not table lock**: table lock block tất cả writes → quá nguy hiểm.
Advisory lock chỉ block code cố ý acquire cùng key.

### 3.2 kafka_pause_consumer — Stop consumer container
**Mechanism**: `docker stop shopvn-cdc-lag-exporter`. Kafka offset không advance,
data stale dần.

**Rollback**: `docker start <container>`. Consumer tự rejoin group.

**Observation**: Sau ~30s pause, `cdc_lag_seconds` metric tăng. SLA check DAG
detect và fire alert.

### 3.3 mysql_kill_connections — KILL 5 random connections
**Mechanism**:
```sql
SELECT GROUP_CONCAT('KILL ', id, ';' SEPARATOR ' ')
FROM information_schema.processlist
WHERE COMMAND != 'Daemon' AND USER != 'system user'
ORDER BY RAND() LIMIT 5;
```
→ Execute concat string.

**Rollback**: Tự động — connection pools (CDC consumer, Faker) auto-reconnect.

**Real-world relevance**: simulate MySQL crash hoặc force connection drop. Test
clients có proper retry + connection pooling không.

### 3.4 network_lag — tc qdisc netem delay
**Mechanism**:
```bash
docker exec shopvn-postgres tc qdisc add dev eth0 root netem delay 300ms 50ms
```
→ Mọi traffic in/out container Postgres trễ 300ms ± 50ms jitter.

**Caveat**: Cần `--cap-add NET_ADMIN`. Nếu Docker host không cho phép, command
fail silent (returns error trong observations.error).

**Rollback**: `tc qdisc del dev eth0 root`.

**Use case**: simulate slow network giữa data center, hoặc nội bộ network
contention.

### 3.5 cdc_consumer_crash — SIGKILL container
**Mechanism**: `docker kill --signal=KILL shopvn-cdc-lag-exporter`.

**Rollback**: Docker `restart: unless-stopped` policy tự re-launch. Service
nhận `recovery_s` = thời gian docker quyết định restart + container init time.

**Difference vs kafka_pause_consumer**: kill -9 mô phỏng OOM crash, không graceful.
Test Docker's restart policy hoạt động.

### 3.6 faker_pause — Stop data generator
**Mechanism**: `docker stop shopvn-data-generator`. OLTP không có new orders/users.

**Rollback**: `docker start`. Faker resume.

**Use case**: simulate upstream system outage. Test downstream freshness SLA
trigger và alert team.

## 4. Experiment flow chi tiết

```
[User/DAG]                       [Chaos Service]                   [Postgres]    [Container target]
    │                                  │                                │              │
    │ POST /chaos/start                │                                │              │
    │ {experiment, duration_s,         │                                │              │
    │  triggered_by, notes}            │                                │              │
    ├─────────────────────────────────▶│                                │              │
    │                                  │ 1. validate experiment in dict │              │
    │                                  │                                │              │
    │                                  │ 2. SELECT count(*) WHERE       │              │
    │                                  │    status='running'            │              │
    │                                  ├───────────────────────────────▶│              │
    │                                  │◀───[0 = ok to proceed]────────┤              │
    │                                  │                                │              │
    │                                  │ 3. SELECT enabled FROM         │              │
    │                                  │    chaos_control               │              │
    │                                  ├───────────────────────────────▶│              │
    │                                  │◀───[true = ok]────────────────┤              │
    │                                  │                                │              │
    │                                  │ 4. INSERT chaos_experiments    │              │
    │                                  │    RETURNING chaos_id          │              │
    │                                  ├───────────────────────────────▶│              │
    │                                  │◀───[chaos_id=42]──────────────┤              │
    │                                  │                                │              │
    │◀─[202 + chaos_id=42]─────────────┤                                │              │
    │                                  │                                │              │
    │                                  │ ── BackgroundTask spawned ──   │              │
    │                                  │ 5. POST telegram-bridge       │              │
    │                                  │    "🐒 Chaos started"          │              │
    │                                  │                                │              │
    │                                  │ 6. inject_fn(target)           │              │
    │                                  ├────────────────────────────────────────────────▶│
    │                                  │    docker stop / kill / exec    │              │ FAULT
    │                                  │◀────[result dict]──────────────────────────────┤
    │                                  │                                │              │
    │                                  │ 7. await sleep(duration_s)     │              │ ⏱
    │                                  │                                │              │
    │                                  │ 8. rollback_fn(state)          │              │
    │                                  ├────────────────────────────────────────────────▶│ RECOVERY
    │                                  │◀────[state dict]───────────────────────────────┤
    │                                  │                                │              │
    │                                  │ 9. GET jaeger:16686/api/traces │              │
    │                                  │    ?service=gdpr&tags=error    │              │
    │                                  │    → error_spans count         │              │
    │                                  │                                │              │
    │                                  │ 10. SELECT count(*) FROM       │              │
    │                                  │     pipeline_runs WHERE        │              │
    │                                  │     started_at > $1 AND        │              │
    │                                  │     status='failed'            │              │
    │                                  ├───────────────────────────────▶│              │
    │                                  │◀────[0 = no dag failures]─────┤              │
    │                                  │                                │              │
    │                                  │ 11. UPDATE chaos_experiments   │              │
    │                                  │     SET status='completed',    │              │
    │                                  │         observations=$1,       │              │
    │                                  │         recovery_s=$2          │              │
    │                                  ├───────────────────────────────▶│              │
    │                                  │                                │              │
    │                                  │ 12. POST telegram-bridge       │              │
    │                                  │     "✅ Recovery in 31s,        │              │
    │                                  │      0 errors, 0 DAG failures" │              │
    │                                  │                                │              │
    │ GET /chaos/status/42 (later)     │                                │              │
    ├─────────────────────────────────▶│ SELECT * FROM chaos_experiments│              │
    │                                  ├───────────────────────────────▶│              │
    │                                  │◀──[row]───────────────────────┤              │
    │◀─[chaos_id, status, observations]┤                                │              │
```

## 5. Safety guards — không gây outage thật

### 5.1 Concurrent experiment check
```python
running = await pg.fetchval(
    "SELECT COUNT(*) FROM audit.chaos_experiments WHERE status='running'"
)
if running and req.triggered_by.startswith("scheduled"):
    raise HTTPException(409, "Another chaos experiment is running")
```

Scheduled triggers bị block nếu có experiment running. Manual triggers vẫn cho —
operator chịu trách nhiệm.

### 5.2 Control flag
```sql
SELECT enabled FROM audit.chaos_control WHERE control_key='hourly_dag_enabled';
```

`hourly_dag_enabled = FALSE` → scheduled DAG skip. Toggle via API:
```bash
curl -X POST "http://localhost:8095/chaos/control?enabled=false&updated_by=oncall"
```

### 5.3 Working hours skip
DAG check:
```python
if 8 <= datetime.utcnow().hour < 18:
    return SKIPPED  # working hours UTC
```

Chỉ chaos ngoài giờ làm việc UTC (đêm SEA tương đối ổn).

### 5.4 Auto rollback even on exception
```python
try:
    inject_fn(target)
    await asyncio.sleep(duration_s)
    rollback_fn(...)
except Exception as e:
    # ROLLBACK ANYWAY
    try:
        rollback_fn(...)
    except: pass
    UPDATE status='failed'
```

Dù inject crash giữa chừng vẫn cố rollback. Tránh fault persist.

### 5.5 Recovery time SLA
DAG `chaos_hourly.py` fail nếu `recovery_s > 180`:
```python
if recovery > 180:
    raise RuntimeError(f"Took {recovery}s — exceed 180s SLA")
```

→ Pages oncall (qua Airflow callback → Telegram).

### 5.6 Experiments KHÔNG modify data
Tất cả 6 experiments: stop/kill/pause/lag. **Không DROP table, không UPDATE rows**.
Data chaos tách riêng vào `scripts/chaos_monkey.py` (CLI, manual trigger only).

## 6. Hourly DAG flow

```
[Airflow Scheduler]                  [Chaos Hourly DAG]                      [Chaos Service]
       │                                     │                                       │
       │ trigger 0 * * * *                   │                                       │
       ├────────────────────────────────────▶│                                       │
       │                                     │ Task 1: trigger_random_experiment    │
       │                                     │                                       │
       │                                     │ Check working hours UTC               │
       │                                     │   8 ≤ hour < 18 → return SKIPPED      │
       │                                     │                                       │
       │                                     │ GET /chaos/control                    │
       │                                     ├──────────────────────────────────────▶│
       │                                     │◀───[enabled=true]─────────────────────┤
       │                                     │                                       │
       │                                     │ experiment = random.choice([          │
       │                                     │   postgres_slow,                      │
       │                                     │   kafka_pause_consumer,               │
       │                                     │   mysql_kill_connections,             │
       │                                     │   cdc_consumer_crash,                 │
       │                                     │   faker_pause                         │
       │                                     │ ])                                    │
       │                                     │ duration = random(30, 90)             │
       │                                     │                                       │
       │                                     │ POST /chaos/start                     │
       │                                     ├──────────────────────────────────────▶│
       │                                     │◀───[chaos_id=42, status=running]─────┤
       │                                     │                                       │
       │                                     │ xcom_push(chaos_id, duration)         │
       │                                     │                                       │
       │                                     │ Task 2: wait_for_completion           │
       │                                     │                                       │
       │                                     │ Poll mỗi 10s, max duration+30s        │
       │                                     │                                       │
       │                                     │ GET /chaos/status/42                  │
       │                                     ├──────────────────────────────────────▶│
       │                                     │◀──[status=running]────────────────────┤
       │                                     │ ... wait ...                          │
       │                                     │ GET /chaos/status/42                  │
       │                                     ├──────────────────────────────────────▶│
       │                                     │◀──[status=completed, recovery_s=31]──┤
       │                                     │                                       │
       │                                     │ if recovery > 180: RAISE              │
       │                                     │ else return "ok"                      │
       │                                     │                                       │
       │◀───[task success/fail]──────────────┤                                       │
```

## 7. Failure modes & graceful degradation

| Failure | Behavior | Recovery |
|---|---|---|
| Inject function raises | `except` block catches, mark `failed`, try rollback anyway | Manual rollback nếu fault persist |
| Rollback function raises | Log warning, status='failed', notify Telegram | Manual `docker start <container>` |
| Telegram bridge down | `notify_telegram` log warning, không fail cascade | Cascade vẫn complete; tail logs để xem observations |
| Postgres unreachable trong task | BackgroundTask crash, audit row stuck `running` | Cleanup job: `UPDATE chaos_experiments SET status='aborted' WHERE status='running' AND started_at < NOW() - INTERVAL '10 min'` |
| Container target không exist | Docker command error, recorded trong observations.error | Verify target name in `docker ps` |
| Concurrent scheduled chaos | 409 returned, DAG task skipped | Wait cho experiment hiện tại finish |
| Hourly DAG fail vì recovery > 180s | DAG marked failed, oncall paged (Telegram alert) | Investigate slow recovery service |
| network_lag fail (no NET_ADMIN) | `tc qdisc` error recorded, fault không inject | Run Docker với `--cap-add NET_ADMIN` hoặc disable experiment |

## 8. Debugging cheatsheet

```bash
# Verify service alive
curl http://localhost:8095/health

# List 6 available experiments
make chaos-list

# Trigger ngay 1 chaos quick test
make chaos-trigger

# History 10 most recent
make chaos-history

# Toggle hourly DAG off/on
make chaos-control-off
make chaos-control-on

# Stuck running experiments?
docker exec shopvn-postgres psql -U postgres -d warehouse -c \
  "SELECT chaos_id, started_at, experiment, status FROM audit.chaos_experiments
    WHERE status='running'"

# Force cleanup stuck experiment (DANGER):
docker exec shopvn-postgres psql -U postgres -d warehouse -c \
  "UPDATE audit.chaos_experiments SET status='aborted', ended_at=NOW()
    WHERE status='running' AND started_at < NOW() - INTERVAL '10 min'"

# Test rollback manually nếu fault persist
docker start shopvn-cdc-lag-exporter        # restart paused consumer
docker exec shopvn-postgres tc qdisc del dev eth0 root  # remove network lag

# View chaos trace in Jaeger
# http://localhost:16686/search?service=shopvn-chaos-service

# Watch DAG trigger
docker logs -f shopvn-airflow-scheduler | grep chaos_hourly

# Container logs
docker logs -f shopvn-chaos-service
```

## 9. Performance & observation patterns

### 9.1 What chaos service observes

```
observations: {
  "error_spans": N,          # Jaeger query: span.tag.error=true trong window
  "dag_failures": N,         # metadata.pipeline_runs.status='failed' since start
  "recovery_s": N,           # actual seconds từ inject tới rollback complete
  "inject_result": {...},    # output từ inject function (vd: "stopped": "container")
  "rollback_state": {...}    # output từ rollback function
}
```

### 9.2 Pattern: graceful failure detection

Một service có proper retry → ít error spans trong window.
Service không có retry → spike error spans → cần fix.

```
postgres_slow chạy 60s:
  - Service có proper timeout + retry: 0-2 error spans
  - Service không có: 50+ error spans → flag để fix
```

### 9.3 Pattern: DAG resilience check

```
faker_pause 90s:
  - ETL DAG retry policy work: 0 DAG failures
  - DAG không retry: 1 failure → tighten timeout / add retry
```

### 9.4 KPI tracking qua time

```sql
-- Recovery time trending
SELECT experiment, AVG(recovery_s), MAX(recovery_s), COUNT(*)
FROM audit.chaos_experiments
WHERE status='completed' AND started_at > NOW() - INTERVAL '30 days'
GROUP BY experiment;

-- Error span correlation
SELECT experiment,
       AVG((observations->>'error_spans')::int) AS avg_errors,
       AVG((observations->>'dag_failures')::int) AS avg_dag_fails
FROM audit.chaos_experiments
WHERE status='completed'
GROUP BY experiment;
```

## 10. Extension guide

### 10.1 Thêm experiment mới

```python
# experiments.py
def my_new_experiment_inject(target: str) -> dict:
    """Inject fault — return state dict cần cho rollback."""
    # vd: corrupt 1 specific config file in container
    run(["docker", "exec", target, "sh", "-c",
         "mv /etc/myapp/config.yaml /tmp/config.yaml.bak"])
    return {"backup_path": "/tmp/config.yaml.bak"}

def my_new_experiment_rollback(state: dict, target: str) -> dict:
    """Rollback dựa vào state từ inject."""
    backup = state.get("backup_path")
    if backup:
        run(["docker", "exec", target, "sh", "-c",
             f"mv {backup} /etc/myapp/config.yaml"])
    return {"restored": True}

# Add to registry
EXPERIMENTS["my_new_experiment"] = (
    my_new_experiment_inject,
    my_new_experiment_rollback,
    "shopvn-target-container",   # default target
)
```

Restart chaos-service → endpoint tự pick up.

### 10.2 Thêm safety guard

Trong `app.py:start_chaos()`:
```python
# Custom check: skip during DB backup window (e.g., 02:00-03:00 UTC)
if datetime.utcnow().hour == 2:
    raise HTTPException(403, "Backup window active — skipping chaos")

# Custom check: only experiments tagged "safe" trong production
SAFE_EXPERIMENTS = {"postgres_slow", "kafka_pause_consumer"}
if os.getenv("DEPLOY_ENV") == "prod" and req.experiment not in SAFE_EXPERIMENTS:
    raise HTTPException(403, f"{req.experiment} not in production safe list")
```

### 10.3 Add observation source

Hiện tại quan sát error spans + DAG failures. Thêm:
```python
async def query_prometheus_alerts(since: datetime) -> int:
    """Count Prometheus alerts firing during chaos window."""
    async with httpx.AsyncClient() as client:
        r = await client.get("http://alertmanager:9093/api/v2/alerts",
                              params={"active": "true"})
    if r.status_code != 200:
        return 0
    return len([a for a in r.json() if a.get("startsAt") > since.isoformat()])
```

Append vào `observations` dict.

### 10.4 Custom DAG schedules

```python
# Run chaos chỉ Saturday 22:00 UTC
schedule="0 22 * * 6"

# Run mỗi 4 tiếng
schedule="0 */4 * * *"

# Chỉ working hours (testing in pre-prod env)
schedule="0 10,14 * * 1-5"
```

### 10.5 Game day scenarios (multi-experiment)

Future: build "scenario" composing multiple experiments:
```yaml
# governance/chaos_scenarios/peak_hour_simulation.yml
name: peak-hour-simulation
description: Simulate Black Friday peak với chained failures
sequence:
  - experiment: faker_pause
    duration_s: 30
  - delay: 10
  - experiment: postgres_slow
    duration_s: 45
  - delay: 5
  - experiment: kafka_pause_consumer
    duration_s: 20
```

→ Add endpoint `POST /chaos/scenario/{name}`.

---

**Tổng kết**: 6 experiments cover OLTP + warehouse + streaming + CDC + generator.
Auto-rollback bắt buộc, 5 safety guards layer. Hourly DAG random với working
hours skip. Tracking trong `audit.chaos_experiments` cho post-mortem. Mọi
chaos visible trong Jaeger qua error spans + Telegram bridge cho real-time
notify.

Mở [http://localhost:16686/search?service=shopvn-chaos-service](http://localhost:16686/search?service=shopvn-chaos-service)
→ thấy spans `chaos.experiment` → `chaos.inject` → `chaos.rollback` → `chaos.observe`.
