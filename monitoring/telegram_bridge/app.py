"""
============================================================
Telegram Bridge — Webhook → Telegram Bot
============================================================
FastAPI service nhận webhook từ Alertmanager + Airflow callbacks
và gửi message tới Telegram channel/chat.

Setup:
1. Tạo bot qua @BotFather → lấy TELEGRAM_BOT_TOKEN
2. Add bot vào group/channel, lấy TELEGRAM_CHAT_ID
   (cách lấy: gửi 1 tin nhắn tới bot, mở
    https://api.telegram.org/bot<TOKEN>/getUpdates)
3. Set 2 env vars vào .env file
4. Restart docker compose

Endpoints:
- POST /alert     → Alertmanager webhook format
- POST /airflow   → Custom Airflow callback format
- POST /custom    → Raw message
- GET  /health    → Health check
============================================================
"""

import os
from typing import Any, Dict, List, Optional

import httpx
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel

from otel_init import init_tracing, instrument_fastapi

init_tracing("shopvn-telegram-bridge")
app = FastAPI(title="ShopVN Telegram Bridge", version="1.0.0")
instrument_fastapi(app)

# ============================================================
# Config
# ============================================================

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()
TELEGRAM_API = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

ENABLED = bool(BOT_TOKEN and CHAT_ID)


# ============================================================
# Telegram client
# ============================================================

async def send_telegram(text: str, parse_mode: str = "HTML") -> Dict[str, Any]:
    """Gửi message tới Telegram. Trả về response JSON từ Telegram API."""
    if not ENABLED:
        print(f"[SKIP] Telegram not configured. Would send:\n{text}")
        return {"skipped": True, "reason": "credentials not set"}

    payload = {
        "chat_id": CHAT_ID,
        "text": text,
        "parse_mode": parse_mode,
        "disable_web_page_preview": True,
    }
    async with httpx.AsyncClient(timeout=10.0) as client:
        r = await client.post(TELEGRAM_API, json=payload)
        if r.status_code != 200:
            print(f"[ERROR] Telegram API: {r.status_code} {r.text}")
            raise HTTPException(status_code=502, detail=f"Telegram error: {r.text}")
        return r.json()


# ============================================================
# Formatters
# ============================================================

SEVERITY_EMOJI = {
    "critical": "🚨",
    "warning":  "⚠️",
    "info":     "ℹ️",
}


def format_alertmanager_alert(alert: Dict[str, Any]) -> str:
    """Format 1 alert từ Alertmanager payload."""
    labels = alert.get("labels", {})
    annotations = alert.get("annotations", {})
    status = alert.get("status", "firing")

    severity = labels.get("severity", "info").lower()
    emoji = SEVERITY_EMOJI.get(severity, "📢")
    state_emoji = "🔥" if status == "firing" else "✅"

    alertname = labels.get("alertname", "Unknown")
    summary = annotations.get("summary", "")
    description = annotations.get("description", "")
    team = labels.get("team", "")
    runbook = annotations.get("runbook_url", "")

    lines = [
        f"{state_emoji} {emoji} <b>[{status.upper()}] {alertname}</b>",
        f"<b>Severity:</b> {severity}",
    ]
    if team:
        lines.append(f"<b>Team:</b> {team}")
    if summary:
        lines.append(f"\n<b>Summary:</b> {summary}")
    if description:
        lines.append(f"<b>Details:</b> {description}")
    if runbook:
        lines.append(f"\n📖 <a href='{runbook}'>Runbook</a>")
    return "\n".join(lines)


def format_airflow_message(payload: Dict[str, Any]) -> str:
    """Format Airflow task/DAG failure notification."""
    dag = payload.get("dag_id", "unknown")
    task = payload.get("task_id", "")
    run_id = payload.get("run_id", "")
    state = payload.get("state", "failed")
    log_url = payload.get("log_url", "")
    message = payload.get("message", "")

    icon = "❌" if state == "failed" else "✅"
    lines = [
        f"{icon} <b>Airflow {state.upper()}</b>",
        f"<b>DAG:</b> <code>{dag}</code>",
    ]
    if task:
        lines.append(f"<b>Task:</b> <code>{task}</code>")
    if run_id:
        lines.append(f"<b>Run:</b> <code>{run_id[:40]}</code>")
    if message:
        lines.append(f"\n<b>Message:</b> {message[:500]}")
    if log_url:
        lines.append(f"\n📜 <a href='{log_url}'>View logs</a>")
    return "\n".join(lines)


# ============================================================
# Pydantic models
# ============================================================

class AirflowPayload(BaseModel):
    dag_id: str
    task_id: Optional[str] = None
    run_id: Optional[str] = None
    state: str = "failed"
    log_url: Optional[str] = None
    message: Optional[str] = None


class CustomPayload(BaseModel):
    text: str
    parse_mode: Optional[str] = "HTML"


# ============================================================
# Endpoints
# ============================================================

@app.get("/health")
async def health():
    return {
        "status": "ok",
        "telegram_configured": ENABLED,
    }


@app.post("/alert")
async def alertmanager_webhook(request: Request):
    """Endpoint cho Alertmanager.

    Alertmanager gửi payload format:
    {
      "alerts": [{"labels": {...}, "annotations": {...}, "status": "firing"}, ...]
    }
    """
    payload = await request.json()
    alerts: List[Dict[str, Any]] = payload.get("alerts", [])
    if not alerts:
        return {"status": "ok", "sent": 0, "reason": "no alerts in payload"}

    sent_count = 0
    for alert in alerts:
        text = format_alertmanager_alert(alert)
        await send_telegram(text)
        sent_count += 1

    return {"status": "ok", "sent": sent_count}


@app.post("/airflow")
async def airflow_webhook(payload: AirflowPayload):
    """Endpoint cho Airflow callbacks (DAG/task failures)."""
    text = format_airflow_message(payload.dict())
    result = await send_telegram(text)
    return {"status": "ok", "telegram": result}


@app.post("/custom")
async def custom_message(payload: CustomPayload):
    """Gửi raw text message — dùng cho test hoặc custom alerts."""
    result = await send_telegram(payload.text, parse_mode=payload.parse_mode or "HTML")
    return {"status": "ok", "telegram": result}


@app.get("/")
async def root():
    return {
        "service": "ShopVN Telegram Bridge",
        "endpoints": ["/health", "/alert", "/airflow", "/custom"],
        "telegram_configured": ENABLED,
    }
