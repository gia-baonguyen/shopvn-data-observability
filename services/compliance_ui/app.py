"""
============================================================
Compliance Dashboard — UI cho DPO/auditor
============================================================
FastAPI + Jinja2. Read-only views into:
  - audit.pii_columns_registry  (PII inventory)
  - audit.access_log            (recent PII accesses)
  - audit.gdpr_log              (forget tickets)
  - audit.policy_violations     (active violations)

Routes:
  GET /                  Overview + compliance score
  GET /pii-inventory     Bảng PII columns
  GET /access-audit      Recent access events
  GET /gdpr-requests     Forget tickets queue
  GET /policy-violations Active violations
  GET /api/score         JSON compliance metrics

Port: 8093
============================================================
"""

import logging
import os
from pathlib import Path
from typing import Any, Dict, List

import asyncpg
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from otel_init import init_tracing, instrument_fastapi

init_tracing("shopvn-compliance-ui")


# ============================================================
# Config
# ============================================================

logging.basicConfig(level=logging.INFO,
                    format="[%(asctime)s] %(levelname)s compliance: %(message)s")
log = logging.getLogger("compliance")

PG_HOST = os.getenv("POSTGRES_HOST", "postgres")
PG_USER = os.getenv("POSTGRES_USER", "postgres")
PG_PASSWORD = os.getenv("POSTGRES_PASSWORD", "postgres")
PG_DB = os.getenv("POSTGRES_DB", "warehouse")

app = FastAPI(title="ShopVN Compliance Dashboard", version="0.1.0")
instrument_fastapi(app)

BASE_DIR = Path(__file__).parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

# Inject "now" as global cho mọi template
from datetime import datetime
templates.env.globals["now"] = lambda: datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")

if (BASE_DIR / "static").exists():
    app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")


async def pg_conn():
    return await asyncpg.connect(host=PG_HOST, port=5432, user=PG_USER,
                                  password=PG_PASSWORD, database=PG_DB)


# ============================================================
# Query helpers
# ============================================================

async def get_pii_inventory() -> List[Dict]:
    pg = await pg_conn()
    try:
        rows = await pg.fetch("""
            SELECT schema_name, table_name, column_name, classification,
                   masking_policy, source, registered_at
            FROM audit.pii_columns_registry
            ORDER BY classification DESC, schema_name, table_name, column_name
        """)
    finally:
        await pg.close()
    return [dict(r) for r in rows]


async def get_recent_access(limit: int = 100) -> List[Dict]:
    pg = await pg_conn()
    try:
        rows = await pg.fetch("""
            SELECT event_time, db_user, schema_name || '.' || table_name AS table_fq,
                   operation, pii_columns, row_count, classification,
                   LEFT(query_excerpt, 80) AS query_preview
            FROM audit.access_log
            WHERE classification IN ('confidential', 'restricted')
            ORDER BY event_time DESC
            LIMIT $1
        """, limit)
    finally:
        await pg.close()
    return [dict(r) for r in rows]


async def get_gdpr_tickets() -> List[Dict]:
    pg = await pg_conn()
    try:
        rows = await pg.fetch("""
            SELECT ticket_id, user_id, requested_by, reason, status,
                   requested_at, completed_at,
                   affected_rows, error_message,
                   EXTRACT(EPOCH FROM (
                       COALESCE(completed_at, NOW()) - requested_at
                   )) AS latency_seconds
            FROM audit.gdpr_log
            ORDER BY requested_at DESC
            LIMIT 50
        """)
    finally:
        await pg.close()
    import json
    out = []
    for r in rows:
        d = dict(r)
        if isinstance(d.get("affected_rows"), str):
            d["affected_rows"] = json.loads(d["affected_rows"])
        out.append(d)
    return out


async def get_policy_violations() -> List[Dict]:
    pg = await pg_conn()
    try:
        rows = await pg.fetch("""
            SELECT violation_id, detected_at, policy_name, severity,
                   target, description, resolved, resolved_at, resolved_by
            FROM audit.policy_violations
            ORDER BY resolved ASC, detected_at DESC
            LIMIT 100
        """)
    finally:
        await pg.close()
    return [dict(r) for r in rows]


async def get_compliance_score() -> Dict[str, Any]:
    """Tính compliance score (0-100) dựa trên 4 metrics."""
    pg = await pg_conn()
    try:
        # PII coverage: % tables có PII đã registered
        pii_total = await pg.fetchval(
            "SELECT COUNT(DISTINCT schema_name || '.' || table_name) FROM audit.pii_columns_registry")

        # Audit coverage: % PII tables có trigger
        audit_count = await pg.fetchval("""
            SELECT COUNT(DISTINCT (event_object_schema, event_object_table))
            FROM information_schema.triggers
            WHERE trigger_name LIKE 'trg_audit_%_write'
        """)
        audit_pct = round(100 * audit_count / max(pii_total, 1), 1)

        # Recent PII access (7 ngày)
        recent_access = await pg.fetchval("""
            SELECT COUNT(*) FROM audit.access_log
             WHERE event_time > NOW() - INTERVAL '7 days'
               AND classification IN ('confidential', 'restricted')
        """)

        # Active violations
        active_errors = await pg.fetchval(
            "SELECT COUNT(*) FROM audit.policy_violations WHERE NOT resolved AND severity='error'")
        active_warns = await pg.fetchval(
            "SELECT COUNT(*) FROM audit.policy_violations WHERE NOT resolved AND severity='warn'")

        # GDPR backlog
        pending_gdpr = await pg.fetchval(
            "SELECT COUNT(*) FROM audit.gdpr_log WHERE status IN ('pending', 'in_progress')")
        completed_gdpr = await pg.fetchval(
            "SELECT COUNT(*) FROM audit.gdpr_log WHERE status='completed'")

        # Score weights:
        #   + 30 nếu audit coverage = 100%
        #   + 30 nếu active errors = 0
        #   + 20 nếu pending GDPR < 5
        #   + 20 nếu warnings ≤ 3
        score = 0
        score += 30 if audit_pct >= 100 else int(30 * audit_pct / 100)
        score += 30 if active_errors == 0 else max(0, 30 - active_errors * 5)
        score += 20 if pending_gdpr < 5 else max(0, 20 - pending_gdpr)
        score += 20 if active_warns <= 3 else max(0, 20 - active_warns * 2)
        score = max(0, min(100, score))
    finally:
        await pg.close()

    return {
        "score": score,
        "audit_coverage_pct": audit_pct,
        "pii_tables_total": pii_total,
        "pii_tables_with_audit": audit_count,
        "recent_pii_access_7d": recent_access,
        "active_violation_errors": active_errors,
        "active_violation_warns": active_warns,
        "gdpr_pending": pending_gdpr,
        "gdpr_completed": completed_gdpr,
    }


# ============================================================
# Routes
# ============================================================

@app.get("/health")
async def health():
    return {"status": "ok", "service": "compliance_ui"}


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    score = await get_compliance_score()
    violations = await get_policy_violations()
    gdpr = await get_gdpr_tickets()
    recent_access = await get_recent_access(limit=10)
    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "score": score,
            "recent_violations": [v for v in violations if not v["resolved"]][:5],
            "recent_gdpr": gdpr[:5],
            "recent_access": recent_access[:8],
        },
    )


@app.get("/pii-inventory", response_class=HTMLResponse)
async def pii_inventory(request: Request):
    inventory = await get_pii_inventory()
    return templates.TemplateResponse(
        "pii_inventory.html",
        {"request": request, "inventory": inventory},
    )


@app.get("/access-audit", response_class=HTMLResponse)
async def access_audit(request: Request):
    accesses = await get_recent_access(limit=200)
    return templates.TemplateResponse(
        "access_audit.html",
        {"request": request, "accesses": accesses},
    )


@app.get("/gdpr-requests", response_class=HTMLResponse)
async def gdpr_requests(request: Request):
    tickets = await get_gdpr_tickets()
    return templates.TemplateResponse(
        "gdpr_requests.html",
        {"request": request, "tickets": tickets},
    )


@app.get("/policy-violations", response_class=HTMLResponse)
async def policy_violations(request: Request):
    violations = await get_policy_violations()
    return templates.TemplateResponse(
        "policy_violations.html",
        {"request": request, "violations": violations},
    )


@app.get("/api/score", response_class=JSONResponse)
async def api_score():
    return await get_compliance_score()


@app.get("/lineage", response_class=HTMLResponse)
async def lineage_page(request: Request, table: str = "raw_users"):
    """Lineage page — show upstream/downstream qua Marquez API."""
    import os
    import httpx as _httpx
    marquez_url = os.getenv("MARQUEZ_URL", "http://marquez:5000")

    # Auto-detect namespace + name
    if ":" in table:
        namespace, name = table.split(":", 1)
    elif table.startswith("raw_"):
        namespace, name = "postgres", f"warehouse.raw.{table}"
    elif table.startswith("stg_"):
        namespace, name = "postgres", f"warehouse.staging.{table}"
    elif table.startswith(("dim_", "fct_")):
        namespace, name = "postgres", f"warehouse.marts.{table}"
    else:
        namespace, name = "postgres", table

    upstream, downstream, error = [], [], None
    try:
        async with _httpx.AsyncClient(timeout=5.0) as client:
            r = await client.get(
                f"{marquez_url}/api/v1/lineage",
                params={"nodeId": f"dataset:{namespace}:{name}", "depth": 3},
            )
        if r.status_code == 200:
            data = r.json()
            nodes = {n["id"]: n for n in data.get("graph", [])}
            target_id = f"dataset:{namespace}:{name}"
            if target_id in nodes:
                upstream = [e["origin"] for e in nodes[target_id].get("inEdges", [])]
                downstream = [e["destination"] for e in nodes[target_id].get("outEdges", [])]
        else:
            error = f"Marquez HTTP {r.status_code}"
    except Exception as e:
        error = str(e)

    return templates.TemplateResponse(
        "lineage.html",
        {
            "request": request,
            "namespace": namespace,
            "name": name,
            "table": table,
            "upstream": upstream,
            "downstream": downstream,
            "error": error,
            "marquez_url": marquez_url.replace("marquez:5000", "localhost:3000"),
        },
    )
