"""
============================================================
Contract Registry UI — FastAPI service
============================================================
Browse + tìm kiếm Data Contracts qua web UI.

Endpoints:
- GET /            → List tất cả contracts
- GET /contracts/<name>     → Detail 1 contract
- GET /api/contracts        → JSON list (cho automation)
- GET /api/contracts/<name> → JSON detail
- GET /health
============================================================
"""

import sys
from pathlib import Path
from typing import Any, Dict, List

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

# Add /app to PYTHONPATH để import tools.contracts
sys.path.insert(0, "/app")
sys.path.insert(0, str(Path(__file__).parent))  # cho local otel_init.py

from tools.contracts.loader import (
    ContractV1,
    find_all_contracts,
    load_contract,
)
from otel_init import init_tracing, instrument_fastapi

init_tracing("shopvn-contract-registry")


CONTRACTS_DIR = Path("/app/contracts")

app = FastAPI(title="ShopVN Contract Registry", version="1.0.0")
instrument_fastapi(app)
templates = Jinja2Templates(directory="/app/services/contract_registry/templates")


# ============================================================
# Helpers
# ============================================================

def list_contracts() -> List[ContractV1]:
    return [load_contract(p) for p in find_all_contracts(CONTRACTS_DIR)]


def contract_to_dict(c: ContractV1) -> Dict[str, Any]:
    """Serialize contract to JSON-safe dict."""
    return {
        "name": c.metadata.name,
        "version": c.metadata.version,
        "owner": c.metadata.owner,
        "description": c.metadata.description or "",
        "tags": c.metadata.tags,
        "producer": {
            "system": c.producer.system,
            "database": c.producer.database,
            "table": c.producer.table,
        },
        "consumers": [
            {"team": cn.team, "purpose": cn.purpose, "contact": cn.contact}
            for cn in c.consumers
        ],
        "fields": [
            {
                "name": f.name,
                "type": f.type,
                "nullable": f.nullable,
                "values": f.values,
                "references": f.references,
                "constraint": f.constraint,
                "pii": f.pii,
                "description": f.description,
            }
            for f in c.schema_fields
        ],
        "primary_key": c.primary_key,
        "business_rules": [
            {"id": br.id, "description": br.description, "severity": br.severity}
            for br in c.business_rules
        ],
        "sla": {
            "freshness_minutes": c.sla.freshness_minutes,
            "completeness_pct": c.sla.completeness_pct,
            "availability_pct": c.sla.availability_pct,
        },
        "retention": c.retention,
        "breaking_changes": {
            "notice_period_days": c.breaking_changes.notice_period_days,
            "requires_approval": c.breaking_changes.requires_approval,
        },
    }


# ============================================================
# HTML routes
# ============================================================

@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    contracts = list_contracts()
    return templates.TemplateResponse(
        "index.html",
        {"request": request, "contracts": [contract_to_dict(c) for c in contracts]},
    )


@app.get("/contracts/{name}", response_class=HTMLResponse)
def detail(request: Request, name: str):
    contracts = list_contracts()
    c = next((c for c in contracts if c.metadata.name == name), None)
    if not c:
        raise HTTPException(404, f"Contract '{name}' not found")
    return templates.TemplateResponse(
        "detail.html",
        {"request": request, "c": contract_to_dict(c)},
    )


# ============================================================
# JSON API routes
# ============================================================

@app.get("/api/contracts")
def api_contracts():
    return [contract_to_dict(c) for c in list_contracts()]


@app.get("/api/contracts/{name}")
def api_contract_detail(name: str):
    contracts = list_contracts()
    c = next((c for c in contracts if c.metadata.name == name), None)
    if not c:
        raise HTTPException(404, f"Contract '{name}' not found")
    return contract_to_dict(c)


@app.get("/health")
def health():
    try:
        n = len(list_contracts())
        return {"status": "ok", "contracts": n}
    except Exception as e:
        return {"status": "degraded", "error": str(e)}
