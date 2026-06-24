"""
============================================================
GDPR Right-to-be-Forgotten Service
============================================================
FastAPI service implement Art. 16 BVDLCN 2023 + GDPR Art. 17.

Flow khi nhận forget request:
  1. Validate user_id exists ở MySQL
  2. Create ticket trong audit.gdpr_log (status=pending)
  3. Async background task:
       a. UPDATE MySQL: anonymize PII columns (email/full_name/phone → NULL/[FORGOTTEN])
       b. CDC propagate → warehouse (Debezium tự stream)
       c. Direct UPDATE warehouse raw.raw_users (force, không đợi CDC)
       d. Update ticket status=completed + affected_rows
       e. POST tới telegram-bridge để notify
  4. User polling GET /gdpr/forget-status/{ticket_id}

Pseudonymization (không full DELETE):
  → user_id ở orders vẫn còn → analytics history preserved
  → PII columns NULL → không identify cá nhân được

Endpoints:
  POST /gdpr/forget-request       — Create new request
  GET  /gdpr/forget-status/{id}   — Check ticket status
  GET  /gdpr/audit                — List all forget requests (DPO view)
  GET  /health                    — Health check

Setup env vars:
  MYSQL_HOST, MYSQL_USER, MYSQL_PASSWORD
  POSTGRES_HOST, POSTGRES_USER, POSTGRES_PASSWORD
  TELEGRAM_BRIDGE_URL (optional, vd: http://telegram-bridge:8080)
============================================================
"""

import logging
import os
import uuid
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any, Dict, List, Optional

import asyncpg
import httpx
import pymysql
from fastapi import BackgroundTasks, FastAPI, HTTPException
from pydantic import BaseModel, Field

from otel_init import init_tracing, instrument_fastapi


# ============================================================
# Config + logging
# ============================================================

logging.basicConfig(level=logging.INFO,
                    format="[%(asctime)s] %(levelname)s gdpr: %(message)s")
log = logging.getLogger("gdpr")

MYSQL_HOST = os.getenv("MYSQL_HOST", "mysql")
MYSQL_USER = os.getenv("MYSQL_USER", "root")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "rootpass")
MYSQL_DB = os.getenv("MYSQL_DB", "shopvn_app")

PG_HOST = os.getenv("POSTGRES_HOST", "postgres")
PG_USER = os.getenv("POSTGRES_USER", "postgres")
PG_PASSWORD = os.getenv("POSTGRES_PASSWORD", "postgres")
PG_DB = os.getenv("POSTGRES_DB", "warehouse")

TELEGRAM_BRIDGE_URL = os.getenv("TELEGRAM_BRIDGE_URL", "http://telegram-bridge:8080")


# ============================================================
# Pydantic models
# ============================================================

class ForgetRequest(BaseModel):
    user_id: int = Field(..., gt=0, description="User cần xóa")
    requested_by: str = Field(..., min_length=2, description="Người gửi request (email/username)")
    reason: str = Field("GDPR Art. 17 / BVDLCN Art. 16", description="Lý do")


class TicketResponse(BaseModel):
    ticket_id: str
    user_id: int
    status: str
    requested_at: datetime
    completed_at: Optional[datetime] = None
    affected_rows: Optional[Dict[str, int]] = None
    error_message: Optional[str] = None


# ============================================================
# DB helpers
# ============================================================

def mysql_conn():
    return pymysql.connect(
        host=MYSQL_HOST, port=3306, user=MYSQL_USER,
        password=MYSQL_PASSWORD, database=MYSQL_DB,
        autocommit=False,
    )


async def pg_conn():
    return await asyncpg.connect(
        host=PG_HOST, port=5432, user=PG_USER,
        password=PG_PASSWORD, database=PG_DB,
    )


# ============================================================
# Forget cascade logic
# ============================================================

async def execute_forget_cascade(ticket_id: str, user_id: int):
    """Async cascade: anonymize across MySQL + Postgres → update ticket."""
    from opentelemetry import trace
    tracer = trace.get_tracer("gdpr_cascade")
    log.info("[ticket=%s] Cascade started for user_id=%s", ticket_id, user_id)
    affected: Dict[str, int] = {}
    error_msg: Optional[str] = None

    with tracer.start_as_current_span("gdpr.forget_cascade") as root_span:
        root_span.set_attribute("ticket_id", ticket_id)
        root_span.set_attribute("user_id", user_id)
        try:
            # Update status → in_progress
            pg = await pg_conn()
            await pg.execute(
                "UPDATE audit.gdpr_log SET status='in_progress' WHERE ticket_id=$1",
                ticket_id,
            )

            # === STEP 1: MySQL OLTP anonymize ===
            with tracer.start_as_current_span("mysql.anonymize_user") as span:
                span.set_attribute("db.system", "mysql")
                span.set_attribute("db.statement", "UPDATE users SET email/full_name/phone")
                log.info("[ticket=%s] Step 1: MySQL anonymize", ticket_id)
                my = mysql_conn()
                try:
                    with my.cursor() as cur:
                        cur.execute(
                            "UPDATE users SET email = CONCAT('forgotten_', user_id, '@anonymized.local'),"
                            "                 full_name = '[FORGOTTEN]',"
                            "                 phone = NULL"
                            " WHERE user_id = %s", (user_id,)
                        )
                        affected["mysql.users"] = cur.rowcount
                        span.set_attribute("db.rows_affected", cur.rowcount)
                    my.commit()
                finally:
                    my.close()

            # === STEP 2: Force-update warehouse (không đợi CDC) ===
            with tracer.start_as_current_span("postgres.anonymize_warehouse") as span:
                span.set_attribute("db.system", "postgresql")
                span.set_attribute("db.statement", "UPDATE raw.raw_users SET ...")
                log.info("[ticket=%s] Step 2: Warehouse anonymize", ticket_id)
                result = await pg.execute(
                    "UPDATE raw.raw_users SET email = $1,"
                    "                          full_name = '[FORGOTTEN]',"
                    "                          phone = NULL"
                    " WHERE user_id = $2",
                    f"forgotten_{user_id}@anonymized.local", user_id,
                )
                try:
                    affected["postgres.raw_users"] = int(result.split()[-1])
                except (ValueError, IndexError):
                    affected["postgres.raw_users"] = 0
                span.set_attribute("db.rows_affected", affected["postgres.raw_users"])

            # === STEP 3: Mark ticket complete ===
            with tracer.start_as_current_span("postgres.mark_complete"):
                log.info("[ticket=%s] Step 3: Mark complete, affected=%s", ticket_id, affected)
                await pg.execute(
                    "UPDATE audit.gdpr_log "
                    "SET status='completed', completed_at=NOW(), affected_rows=$1::jsonb "
                    "WHERE ticket_id=$2",
                    __import__("json").dumps(affected), ticket_id,
                )
                await pg.close()

            # === STEP 4: Telegram notify ===
            with tracer.start_as_current_span("telegram.notify_completion"):
                await notify_telegram(
                    f"✅ <b>GDPR Forget completed</b>\n"
                    f"Ticket: <code>{ticket_id}</code>\n"
                    f"User: {user_id}\n"
                    f"Affected: {affected}"
                )

            # === STEP 5: Emit OpenLineage event (best-effort) ===
            try:
                await emit_gdpr_lineage(ticket_id, user_id, affected)
            except Exception as le:
                log.warning("Lineage emit failed: %s", le)

            root_span.set_attribute("mysql.rows_affected", affected.get("mysql.users", 0))
            root_span.set_attribute("postgres.rows_affected", affected.get("postgres.raw_users", 0))
            log.info("[ticket=%s] Cascade SUCCESS", ticket_id)

        except Exception as e:
            log.exception("[ticket=%s] Cascade FAILED: %s", ticket_id, e)
            error_msg = f"{type(e).__name__}: {str(e)[:300]}"
            root_span.record_exception(e)
            root_span.set_attribute("error", True)
            try:
                pg2 = await pg_conn()
                await pg2.execute(
                    "UPDATE audit.gdpr_log "
                    "SET status='failed', completed_at=NOW(), error_message=$1 "
                    "WHERE ticket_id=$2",
                    error_msg, ticket_id,
                )
                await pg2.close()
                await notify_telegram(
                    f"❌ <b>GDPR Forget FAILED</b>\n"
                    f"Ticket: <code>{ticket_id}</code>\n"
                    f"Error: <code>{error_msg[:200]}</code>"
                )
            except Exception:
                log.exception("Failed to update ticket as failed")


async def emit_gdpr_lineage(ticket_id: str, user_id: int, affected: dict):
    """Emit OpenLineage event cho 1 forget cascade.

    Job: gdpr.forget_cascade trong namespace "gdpr".
    Inputs:  mysql.shopvn_app.users (read user_id để validate)
    Outputs: mysql.shopvn_app.users + postgres.warehouse.raw.raw_users
    """
    import json as _json
    import uuid as _uuid
    from datetime import datetime, timezone

    payload_start = {
        "eventType": "START",
        "eventTime": datetime.now(timezone.utc).isoformat(),
        "producer": "shopvn-gdpr-service",
        "schemaURL": "https://openlineage.io/spec/1-0-5/OpenLineage.json",
        "run": {"runId": str(_uuid.uuid4())},
        "job": {"namespace": "gdpr", "name": "gdpr.forget_cascade"},
        "inputs": [{"namespace": "mysql", "name": "shopvn_app.users"}],
        "outputs": [],
    }
    run_id = payload_start["run"]["runId"]
    payload_complete = {
        "eventType": "COMPLETE",
        "eventTime": datetime.now(timezone.utc).isoformat(),
        "producer": "shopvn-gdpr-service",
        "schemaURL": "https://openlineage.io/spec/1-0-5/OpenLineage.json",
        "run": {
            "runId": run_id,
            "facets": {
                "gdpr": {
                    "_producer": "shopvn-gdpr-service",
                    "_schemaURL": "https://openlineage.io/spec/facets/1-0-0/CustomFacet.json",
                    "ticketId": ticket_id,
                    "userId": user_id,
                    "affectedRows": affected,
                }
            },
        },
        "job": {"namespace": "gdpr", "name": "gdpr.forget_cascade"},
        "inputs": [{"namespace": "mysql", "name": "shopvn_app.users"}],
        "outputs": [
            {"namespace": "mysql", "name": "shopvn_app.users"},
            {"namespace": "postgres", "name": "warehouse.raw.raw_users"},
        ],
    }
    marquez_url = os.getenv("MARQUEZ_URL", "http://marquez:5000")
    async with httpx.AsyncClient(timeout=3.0) as client:
        for p in (payload_start, payload_complete):
            try:
                await client.post(f"{marquez_url}/api/v1/lineage", json=p)
            except Exception as e:
                log.warning("Marquez emit fail: %s", e)


async def notify_telegram(text: str):
    """Best-effort Telegram notification via bridge.

    Inject OTel trace context vào HTTP headers để telegram-bridge join
    cùng trace (W3C traceparent propagation).
    """
    try:
        headers = {}
        try:
            from opentelemetry.propagate import inject
            inject(headers)  # adds 'traceparent' + 'tracestate' headers
        except ImportError:
            pass
        async with httpx.AsyncClient(timeout=5.0) as client:
            await client.post(
                f"{TELEGRAM_BRIDGE_URL}/custom",
                json={"text": text},
                headers=headers,
            )
    except Exception as e:
        log.warning("Telegram notify failed: %s", e)


# ============================================================
# FastAPI app
# ============================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("GDPR Service starting. MySQL=%s, Postgres=%s", MYSQL_HOST, PG_HOST)
    yield
    log.info("GDPR Service stopped")


# Init OTel BEFORE FastAPI instance
init_tracing("shopvn-gdpr-service")

app = FastAPI(title="ShopVN GDPR Service", version="0.1.0", lifespan=lifespan)
instrument_fastapi(app)


@app.get("/health")
async def health():
    return {"status": "ok", "service": "gdpr_service"}


@app.post("/gdpr/forget-request", response_model=TicketResponse, status_code=202)
async def create_forget_request(
    req: ForgetRequest,
    background_tasks: BackgroundTasks,
):
    """Submit forget request. Returns ticket_id immediately, cascade chạy async."""
    # Verify user exists in MySQL
    try:
        my = mysql_conn()
        with my.cursor() as cur:
            cur.execute("SELECT user_id FROM users WHERE user_id = %s", (req.user_id,))
            row = cur.fetchone()
        my.close()
    except Exception as e:
        raise HTTPException(503, f"MySQL unreachable: {e}")

    if not row:
        raise HTTPException(404, f"User {req.user_id} not found in MySQL")

    # Create ticket in audit.gdpr_log
    ticket_id = f"gdpr-{uuid.uuid4().hex[:12]}"
    pg = await pg_conn()
    try:
        await pg.execute(
            "INSERT INTO audit.gdpr_log "
            "(ticket_id, user_id, requested_by, reason, status) "
            "VALUES ($1, $2, $3, $4, 'pending')",
            ticket_id, req.user_id, req.requested_by, req.reason,
        )
        row = await pg.fetchrow(
            "SELECT ticket_id, user_id, status, requested_at, completed_at, "
            "affected_rows, error_message "
            "FROM audit.gdpr_log WHERE ticket_id = $1", ticket_id,
        )
    finally:
        await pg.close()

    # Schedule async cascade
    background_tasks.add_task(execute_forget_cascade, ticket_id, req.user_id)

    log.info("Created ticket=%s for user_id=%s by=%s", ticket_id, req.user_id, req.requested_by)
    return TicketResponse(
        ticket_id=row["ticket_id"],
        user_id=row["user_id"],
        status=row["status"],
        requested_at=row["requested_at"],
        completed_at=row["completed_at"],
        affected_rows=row["affected_rows"],
        error_message=row["error_message"],
    )


@app.get("/gdpr/forget-status/{ticket_id}", response_model=TicketResponse)
async def get_forget_status(ticket_id: str):
    pg = await pg_conn()
    try:
        row = await pg.fetchrow(
            "SELECT ticket_id, user_id, status, requested_at, completed_at, "
            "affected_rows, error_message "
            "FROM audit.gdpr_log WHERE ticket_id = $1", ticket_id,
        )
    finally:
        await pg.close()
    if not row:
        raise HTTPException(404, f"Ticket {ticket_id} not found")

    affected = row["affected_rows"]
    if isinstance(affected, str):
        import json
        affected = json.loads(affected)

    return TicketResponse(
        ticket_id=row["ticket_id"],
        user_id=row["user_id"],
        status=row["status"],
        requested_at=row["requested_at"],
        completed_at=row["completed_at"],
        affected_rows=affected,
        error_message=row["error_message"],
    )


@app.get("/gdpr/audit")
async def list_audit(limit: int = 50):
    """List recent forget requests (cho DPO review)."""
    pg = await pg_conn()
    try:
        rows = await pg.fetch(
            "SELECT ticket_id, user_id, requested_by, reason, status, "
            "requested_at, completed_at, affected_rows, error_message "
            "FROM audit.gdpr_log ORDER BY requested_at DESC LIMIT $1", limit,
        )
    finally:
        await pg.close()
    import json
    return {
        "total": len(rows),
        "tickets": [
            {**dict(r), "affected_rows": json.loads(r["affected_rows"]) if isinstance(r["affected_rows"], str) else r["affected_rows"]}
            for r in rows
        ],
    }


@app.get("/")
async def root():
    return {
        "service": "ShopVN GDPR Service",
        "endpoints": [
            "POST /gdpr/forget-request",
            "GET /gdpr/forget-status/{ticket_id}",
            "GET /gdpr/audit",
            "GET /health",
        ],
    }
