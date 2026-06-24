"""
============================================================
OpenLineage Client — Direct HTTP emit
============================================================
Minimal client emit lineage events tới Marquez. Không phụ thuộc
openlineage-python SDK (giảm dependency size).

Format theo OpenLineage spec v1:
  POST /api/v1/lineage
  {
    "eventType": "START" | "COMPLETE" | "FAIL",
    "eventTime": ISO 8601,
    "producer": URI,
    "schemaURL": URL,
    "run": { "runId": UUID },
    "job": { "namespace": str, "name": str },
    "inputs":  [{namespace, name}],
    "outputs": [{namespace, name}]
  }
============================================================
"""

import logging
import os
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional

import httpx

log = logging.getLogger("lineage")

MARQUEZ_URL = os.getenv("MARQUEZ_URL", "http://marquez:5000")
PRODUCER = "shopvn-lineage-client/0.1.0"
SCHEMA_URL = "https://openlineage.io/spec/1-0-5/OpenLineage.json"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _post_event(payload: dict, timeout: float = 3.0) -> bool:
    """Best-effort POST tới Marquez. Returns True nếu accepted."""
    try:
        with httpx.Client(timeout=timeout) as client:
            r = client.post(f"{MARQUEZ_URL}/api/v1/lineage", json=payload)
        if r.status_code in (200, 201):
            return True
        log.warning("Marquez emit fail %d: %s", r.status_code, r.text[:200])
        return False
    except Exception as e:
        log.warning("Marquez emit exception: %s", e)
        return False


def emit_run(
    job_namespace: str,
    job_name: str,
    event_type: str,  # START / COMPLETE / FAIL
    run_id: Optional[str] = None,
    inputs: Optional[List[dict]] = None,
    outputs: Optional[List[dict]] = None,
    facets: Optional[dict] = None,
    job_facets: Optional[dict] = None,
) -> Optional[str]:
    """Emit 1 lineage event. Trả về run_id (generated nếu None passed).

    Args:
        job_namespace: vd "cdc", "gdpr", "dbt"
        job_name: vd "cdc.flush_orders", "gdpr.forget_cascade"
        event_type: "START" | "COMPLETE" | "FAIL"
        run_id: UUID — pass cùng id cho START + COMPLETE pair
        inputs:  [{"namespace": "mysql", "name": "shopvn_app.orders"}]
        outputs: [{"namespace": "postgres", "name": "warehouse.raw.raw_orders"}]
        facets: run-level facets (vd: stats, metadata)
        job_facets: job-level facets (vd: documentation, sourceCode)
    """
    if run_id is None:
        run_id = str(uuid.uuid4())

    inputs = inputs or []
    outputs = outputs or []

    # Normalize inputs/outputs — đảm bảo có namespace + name
    def _norm(items):
        return [
            {"namespace": i["namespace"], "name": i["name"], **{k: v for k, v in i.items() if k not in ("namespace", "name")}}
            for i in items
        ]

    payload = {
        "eventType": event_type,
        "eventTime": _now(),
        "producer": PRODUCER,
        "schemaURL": SCHEMA_URL,
        "run": {
            "runId": run_id,
            **({"facets": facets} if facets else {}),
        },
        "job": {
            "namespace": job_namespace,
            "name": job_name,
            **({"facets": job_facets} if job_facets else {}),
        },
        "inputs": _norm(inputs),
        "outputs": _norm(outputs),
    }
    ok = _post_event(payload)
    if ok:
        log.info("Emitted %s for %s.%s run=%s", event_type, job_namespace, job_name, run_id[:8])
    return run_id


def emit_pair(
    job_namespace: str,
    job_name: str,
    inputs: List[dict],
    outputs: List[dict],
    facets: Optional[dict] = None,
) -> str:
    """Tiện ích: emit START + COMPLETE liên tiếp. Returns run_id."""
    run_id = emit_run(job_namespace, job_name, "START",
                      inputs=inputs, outputs=outputs)
    emit_run(job_namespace, job_name, "COMPLETE", run_id=run_id,
             inputs=inputs, outputs=outputs, facets=facets)
    return run_id


def query_lineage(namespace: str, dataset_name: str, depth: int = 3) -> dict:
    """Query Marquez API → upstream/downstream của 1 dataset."""
    node_id = f"dataset:{namespace}:{dataset_name}"
    try:
        with httpx.Client(timeout=5.0) as client:
            r = client.get(
                f"{MARQUEZ_URL}/api/v1/lineage",
                params={"nodeId": node_id, "depth": depth},
            )
        if r.status_code == 200:
            return r.json()
        return {"error": f"{r.status_code}: {r.text[:200]}"}
    except Exception as e:
        return {"error": str(e)}


def list_datasets(namespace: str) -> List[dict]:
    """List datasets trong 1 namespace."""
    try:
        with httpx.Client(timeout=5.0) as client:
            r = client.get(f"{MARQUEZ_URL}/api/v1/namespaces/{namespace}/datasets")
        if r.status_code == 200:
            return r.json().get("datasets", [])
        return []
    except Exception:
        return []
