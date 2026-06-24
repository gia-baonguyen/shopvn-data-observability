"""
============================================================
ShopVN Chaos Service
============================================================
FastAPI port 8095. POST /chaos/start → spawn BackgroundTask:
  1. Notify Telegram start
  2. Inject fault
  3. Sleep duration
  4. Rollback
  5. Observe: Jaeger error spans + DAG failures
  6. UPDATE audit row + notify completion

Endpoints:
  POST /chaos/start             — Trigger experiment
  GET  /chaos/status/{chaos_id}
  GET  /chaos/list              — Available experiments
  GET  /chaos/history           — Recent runs
  GET  /chaos/control           — Hourly DAG enabled flag
  POST /chaos/control           — Toggle hourly DAG
  GET  /health
============================================================
"""

import asyncio
import json
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from typing import Any, Dict, Optional

import asyncpg
import httpx
from fastapi import BackgroundTasks, FastAPI, HTTPException
from pydantic import BaseModel, Field

from otel_init import init_tracing, instrument_fastapi
from experiments import EXPERIMENTS, list_experiments


# ============================================================
# Config
# ============================================================

logging.basicConfig(level=logging.INFO,
                    format="[%(asctime)s] %(levelname)s chaos: %(message)s")
log = logging.getLogger("chaos")

PG_HOST = os.getenv("POSTGRES_HOST", "postgres")
PG_USER = os.getenv("POSTGRES_USER", "postgres")
PG_PASSWORD = os.getenv("POSTGRES_PASSWORD", "postgres")
PG_DB = os.getenv("POSTGRES_DB", "warehouse")

TELEGRAM_BRIDGE_URL = os.getenv("TELEGRAM_BRIDGE_URL", "http://telegram-bridge:8080")
JAEGER_URL = os.getenv("JAEGER_URL", "http://jaeger:16686")


async def pg_conn():
    return await asyncpg.connect(host=PG_HOST, port=5432, user=PG_USER,
                                  password=PG_PASSWORD, database=PG_DB)


# ============================================================
# Models
# ============================================================

class ChaosRequest(BaseModel):
    experiment: str = Field(..., description="Tên experiment")
    duration_seconds: int = Field(60, ge=10, le=300, description="10-300s")
    target: Optional[str] = Field(None, description="Override container target")
    triggered_by: str = Field("manual:anonymous")
    notes: Optional[str] = None


class ChaosResponse(BaseModel):
    chaos_id: int
    experiment: str
    target: str
    duration_seconds: int
    status: str
    started_at: datetime


# ============================================================
# Helpers
# ============================================================

async def notify_telegram(text: str):
    try:
        headers = {}
        try:
            from opentelemetry.propagate import inject
            inject(headers)
        except ImportError:
            pass
        async with httpx.AsyncClient(timeout=5.0) as client:
            await client.post(f"{TELEGRAM_BRIDGE_URL}/custom",
                              json={"text": text}, headers=headers)
    except Exception as e:
        log.warning("Telegram notify failed: %s", e)


async def query_jaeger_error_count(service: str, since: datetime) -> int:
    """Count error spans trong service từ thời điểm since."""
    try:
        lookback = int((datetime.utcnow() - since).total_seconds() * 1_000_000)
        async with httpx.AsyncClient(timeout=5.0) as client:
            r = await client.get(
                f"{JAEGER_URL}/api/traces",
                params={
                    "service": service,
                    "tag": "error:true",
                    "lookback": f"{lookback}us" if lookback < 3600 * 1_000_000 else "1h",
                    "limit": 100,
                },
            )
        if r.status_code != 200:
            return 0
        return len(r.json().get("data", []))
    except Exception as e:
        log.warning("Jaeger query failed: %s", e)
        return 0


async def query_dag_failures(pg, since: datetime) -> int:
    """Count Airflow DAG runs failed from `since` qua metadata table."""
    try:
        # metadata.pipeline_runs có thể empty — fallback 0
        row = await pg.fetchval(
            "SELECT COUNT(*) FROM metadata.pipeline_runs "
            "WHERE started_at > $1 AND status='failed'",
            since,
        )
        return int(row or 0)
    except Exception:
        return 0


# ============================================================
# Cascade logic
# ============================================================

async def execute_chaos_experiment(chaos_id: int, experiment: str, target: str,
                                    duration_s: int):
    """Background task — inject fault, wait, rollback, observe."""
    from opentelemetry import trace
    tracer = trace.get_tracer("chaos_engine")

    log.info("[chaos=%d] Starting %s on %s for %ds", chaos_id, experiment, target, duration_s)
    pg = await pg_conn()
    start_time = datetime.utcnow()
    rollback_state = {}
    inject_result = {}
    error_msg = None

    with tracer.start_as_current_span("chaos.experiment") as root:
        root.set_attribute("chaos_id", chaos_id)
        root.set_attribute("experiment", experiment)
        root.set_attribute("target", target)
        root.set_attribute("duration_s", duration_s)
        try:
            inject_fn, rollback_fn, _ = EXPERIMENTS[experiment]

            await notify_telegram(
                f"🐒 <b>Chaos started</b>\n"
                f"Experiment: <code>{experiment}</code>\n"
                f"Target: <code>{target}</code>\n"
                f"Duration: {duration_s}s\n"
                f"Chaos ID: {chaos_id}"
            )

            # === Step 1: Inject fault ===
            with tracer.start_as_current_span("chaos.inject") as span:
                span.set_attribute("experiment", experiment)
                inject_result = inject_fn(target)
                log.info("[chaos=%d] Injected: %s", chaos_id, inject_result)

            # === Step 2: Wait duration ===
            await asyncio.sleep(duration_s)

            # === Step 3: Rollback ===
            with tracer.start_as_current_span("chaos.rollback"):
                rollback_state = rollback_fn(inject_result, target)
                log.info("[chaos=%d] Rolled back: %s", chaos_id, rollback_state)

            # === Step 4: Observe ===
            with tracer.start_as_current_span("chaos.observe"):
                # Recovery = thời điểm rollback xong
                rollback_time = datetime.utcnow()
                recovery_s = int((rollback_time - start_time).total_seconds())

                # Count errors trong window
                error_spans = await query_jaeger_error_count(
                    "shopvn-gdpr-service", start_time)
                error_spans += await query_jaeger_error_count(
                    "shopvn-compliance-ui", start_time)
                dag_failures = await query_dag_failures(pg, start_time)

                observations = {
                    "error_spans": error_spans,
                    "dag_failures": dag_failures,
                    "recovery_s": recovery_s,
                    "inject_result": inject_result,
                    "rollback_state": rollback_state,
                }

            # === Step 5: Mark complete ===
            await pg.execute(
                "UPDATE audit.chaos_experiments "
                "SET status='completed', ended_at=NOW(), "
                "    observations=$1::jsonb, recovery_s=$2 "
                "WHERE chaos_id=$3",
                json.dumps(observations), recovery_s, chaos_id,
            )

            await notify_telegram(
                f"✅ <b>Chaos completed</b>\n"
                f"Experiment: <code>{experiment}</code>\n"
                f"Recovery: {recovery_s}s\n"
                f"Error spans observed: {error_spans}\n"
                f"DAG failures: {dag_failures}"
            )
            log.info("[chaos=%d] Completed, recovery_s=%d, errors=%d",
                     chaos_id, recovery_s, error_spans)

        except Exception as e:
            log.exception("[chaos=%d] FAILED: %s", chaos_id, e)
            error_msg = f"{type(e).__name__}: {str(e)[:300]}"
            root.record_exception(e)
            # Best-effort rollback even on failure
            try:
                if experiment in EXPERIMENTS:
                    _, rb, _ = EXPERIMENTS[experiment]
                    rb(inject_result, target)
            except Exception:
                pass
            try:
                await pg.execute(
                    "UPDATE audit.chaos_experiments "
                    "SET status='failed', ended_at=NOW(), notes=$1 "
                    "WHERE chaos_id=$2",
                    error_msg, chaos_id,
                )
                await notify_telegram(
                    f"❌ <b>Chaos FAILED</b>\n"
                    f"Experiment: <code>{experiment}</code>\n"
                    f"Error: <code>{error_msg[:200]}</code>"
                )
            except Exception:
                pass
        finally:
            await pg.close()


# ============================================================
# FastAPI
# ============================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("Chaos Service starting")
    yield
    log.info("Chaos Service stopped")


init_tracing("shopvn-chaos-service")
app = FastAPI(title="ShopVN Chaos Service", version="0.1.0", lifespan=lifespan)
instrument_fastapi(app)


@app.get("/health")
async def health():
    return {"status": "ok", "service": "chaos_service",
            "experiments": list(EXPERIMENTS.keys())}


@app.get("/chaos/list")
async def list_available():
    return list_experiments()


@app.post("/chaos/start", response_model=ChaosResponse, status_code=202)
async def start_chaos(req: ChaosRequest, background_tasks: BackgroundTasks):
    if req.experiment not in EXPERIMENTS:
        raise HTTPException(400, f"Unknown experiment: {req.experiment}")

    pg = await pg_conn()
    try:
        # Safety check: nếu có experiment đang chạy → block
        running = await pg.fetchval(
            "SELECT COUNT(*) FROM audit.chaos_experiments WHERE status='running'"
        )
        if running and req.triggered_by.startswith("scheduled"):
            raise HTTPException(409, "Another chaos experiment is running; skipping scheduled")

        # Safety check: hourly DAG enabled?
        if req.triggered_by.startswith("scheduled"):
            ok = await pg.fetchval(
                "SELECT enabled FROM audit.chaos_control WHERE control_key='hourly_dag_enabled'"
            )
            if not ok:
                raise HTTPException(403, "Hourly chaos DAG is paused via control flag")

        target = req.target or EXPERIMENTS[req.experiment][2]
        row = await pg.fetchrow(
            "INSERT INTO audit.chaos_experiments "
            "(experiment, target, duration_s, triggered_by, status, notes) "
            "VALUES ($1, $2, $3, $4, 'running', $5) "
            "RETURNING chaos_id, started_at",
            req.experiment, target, req.duration_seconds, req.triggered_by, req.notes,
        )
        chaos_id = row["chaos_id"]
    finally:
        await pg.close()

    background_tasks.add_task(
        execute_chaos_experiment, chaos_id, req.experiment, target, req.duration_seconds,
    )
    return ChaosResponse(
        chaos_id=chaos_id, experiment=req.experiment, target=target,
        duration_seconds=req.duration_seconds, status="running",
        started_at=row["started_at"],
    )


@app.get("/chaos/status/{chaos_id}")
async def get_status(chaos_id: int):
    pg = await pg_conn()
    try:
        row = await pg.fetchrow(
            "SELECT chaos_id, started_at, ended_at, experiment, target, "
            "       duration_s, status, observations, recovery_s, notes "
            "FROM audit.chaos_experiments WHERE chaos_id = $1",
            chaos_id,
        )
    finally:
        await pg.close()
    if not row:
        raise HTTPException(404, f"chaos_id {chaos_id} not found")
    d = dict(row)
    if isinstance(d.get("observations"), str):
        d["observations"] = json.loads(d["observations"])
    return d


@app.get("/chaos/history")
async def history(limit: int = 20):
    pg = await pg_conn()
    try:
        rows = await pg.fetch(
            "SELECT chaos_id, started_at, ended_at, experiment, target, "
            "       duration_s, status, recovery_s, triggered_by, observations "
            "FROM audit.chaos_experiments "
            "ORDER BY started_at DESC LIMIT $1",
            limit,
        )
    finally:
        await pg.close()
    out = []
    for r in rows:
        d = dict(r)
        if isinstance(d.get("observations"), str):
            d["observations"] = json.loads(d["observations"])
        out.append(d)
    return {"total": len(out), "experiments": out}


@app.get("/chaos/control")
async def get_control():
    pg = await pg_conn()
    try:
        row = await pg.fetchrow(
            "SELECT * FROM audit.chaos_control WHERE control_key='hourly_dag_enabled'"
        )
    finally:
        await pg.close()
    return dict(row) if row else {"enabled": False}


@app.post("/chaos/control")
async def set_control(enabled: bool, updated_by: str = "manual"):
    pg = await pg_conn()
    try:
        await pg.execute(
            "UPDATE audit.chaos_control "
            "SET enabled=$1, updated_at=NOW(), updated_by=$2 "
            "WHERE control_key='hourly_dag_enabled'",
            enabled, updated_by,
        )
    finally:
        await pg.close()
    return {"control_key": "hourly_dag_enabled", "enabled": enabled, "updated_by": updated_by}


@app.get("/")
async def root():
    return {
        "service": "ShopVN Chaos Service",
        "experiments": list(EXPERIMENTS.keys()),
        "endpoints": [
            "POST /chaos/start",
            "GET /chaos/status/{chaos_id}",
            "GET /chaos/list",
            "GET /chaos/history",
            "GET/POST /chaos/control",
        ],
    }
