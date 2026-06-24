"""
============================================================
ShopVN DataOps Bot — Interactive Telegram assistant
============================================================
Receives Telegram messages via long-polling (getUpdates).
Routes commands:
  /start                — Welcome + commands list
  /help                 — Show help
  /list                 — List runbooks
  /runbook <key>        — Show specific runbook (zero LLM)
  /diagnose <free text> — Heuristic match → runbook, else Gemini fallback
  /status               — Quick health check of ShopVN services

Outbound shares TELEGRAM_BOT_TOKEN with monitoring/telegram_bridge.
Both can coexist: bridge only POSTs sendMessage (outbound), bot polls
getUpdates (inbound). No conflict.

FastAPI exposes /health for docker healthcheck. Polling runs in
background asyncio task.
============================================================
"""

import asyncio
import logging
import os
from contextlib import asynccontextmanager
from typing import Optional

import httpx
from fastapi import FastAPI

from runbooks import (
    RUNBOOKS,
    format_runbook,
    list_runbooks,
    match_runbook,
)
from llm_fallback import diagnose_with_llm, llm_status
from otel_init import init_tracing, instrument_fastapi

init_tracing("shopvn-dataops-bot")

# ============================================================
# Config + logging
# ============================================================

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("dataops_bot")

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
ALLOWED_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()
POLL_TIMEOUT = int(os.getenv("BOT_POLL_TIMEOUT", "25"))

TELEGRAM_API = f"https://api.telegram.org/bot{BOT_TOKEN}"
ENABLED = bool(BOT_TOKEN)

_polling_task: Optional[asyncio.Task] = None
_last_update_id = 0


# ============================================================
# Telegram client helpers
# ============================================================

async def send_message(chat_id: int, text: str) -> None:
    """Send message via Telegram sendMessage API."""
    if not ENABLED:
        log.warning("Bot not configured, would send: %s", text[:80])
        return
    async with httpx.AsyncClient(timeout=15.0) as client:
        try:
            r = await client.post(
                f"{TELEGRAM_API}/sendMessage",
                json={
                    "chat_id": chat_id,
                    "text": text,
                    "parse_mode": "HTML",
                    "disable_web_page_preview": True,
                },
            )
            if r.status_code != 200:
                log.error("sendMessage failed: %s %s", r.status_code, r.text[:200])
        except Exception as e:
            log.error("sendMessage exception: %s", e)


async def get_updates(offset: int) -> list:
    """Long-poll getUpdates."""
    if not ENABLED:
        return []
    async with httpx.AsyncClient(timeout=POLL_TIMEOUT + 10) as client:
        try:
            r = await client.get(
                f"{TELEGRAM_API}/getUpdates",
                params={
                    "offset": offset,
                    "timeout": POLL_TIMEOUT,
                    "allowed_updates": ["message"],
                },
            )
            if r.status_code != 200:
                log.error("getUpdates failed: %s %s", r.status_code, r.text[:200])
                return []
            return r.json().get("result", [])
        except httpx.TimeoutException:
            return []
        except Exception as e:
            log.error("getUpdates exception: %s", e)
            return []


# ============================================================
# Command handlers
# ============================================================

WELCOME = (
    "👋 <b>ShopVN DataOps Bot</b>\n\n"
    "Mình giúp bạn diagnose & fix incidents trong data pipeline.\n\n"
    "<b>Commands:</b>\n"
    "• /list — Liệt kê runbooks\n"
    "• /runbook &lt;key&gt; — Xem runbook (vd: <code>/runbook schema_drift</code>)\n"
    "• /diagnose &lt;text&gt; — Dán alert text, mình match runbook hoặc gọi Gemini\n"
    "• /lineage &lt;table&gt; — Upstream/downstream qua Marquez\n"
    "• /status — Quick health check\n"
    "• /help — Trợ giúp này"
)


async def handle_start(chat_id: int) -> None:
    await send_message(chat_id, WELCOME)


async def handle_help(chat_id: int) -> None:
    await send_message(chat_id, WELCOME)


async def handle_list(chat_id: int) -> None:
    await send_message(chat_id, list_runbooks())


async def handle_runbook(chat_id: int, arg: str) -> None:
    arg = arg.strip().lower()
    if not arg:
        await send_message(
            chat_id,
            "❓ Cần key. Gõ <code>/list</code> để xem options.\n"
            "Ví dụ: <code>/runbook schema_drift</code>",
        )
        return
    if arg not in RUNBOOKS:
        await send_message(
            chat_id,
            f"❌ Runbook <code>{arg}</code> không tồn tại.\n\n"
            f"{list_runbooks()}",
        )
        return
    await send_message(chat_id, format_runbook(arg))


async def handle_diagnose(chat_id: int, text: str) -> None:
    text = text.strip()
    if not text:
        await send_message(
            chat_id,
            "❓ Dán alert text hoặc mô tả vấn đề sau /diagnose.\n"
            "Ví dụ: <code>/diagnose validate_contracts task failed với drift discount_pct</code>",
        )
        return

    # Step 1: Heuristic keyword match → runbook (zero LLM)
    matched = match_runbook(text)
    if matched:
        prefix = f"✅ Matched runbook <code>{matched}</code> từ keywords.\n\n"
        await send_message(chat_id, prefix + format_runbook(matched))
        return

    # Step 2: Fallback Gemini
    await send_message(chat_id, "🤔 Không match runbook nào, thử hỏi Gemini...")
    reply = await diagnose_with_llm(text)
    await send_message(chat_id, reply)


async def handle_lineage(chat_id: int, arg: str) -> None:
    """Query Marquez lineage cho 1 dataset.

    Tìm tự động qua các namespaces phổ biến (mysql, postgres, kafka).
    Format: <table>  hoặc  <namespace>:<dataset>
    """
    arg = arg.strip()
    if not arg:
        await send_message(
            chat_id,
            "❓ <b>/lineage</b> <code>&lt;table&gt;</code>\n\n"
            "Ví dụ:\n"
            "• <code>/lineage raw_users</code>\n"
            "• <code>/lineage warehouse.raw.raw_orders</code>\n"
            "• <code>/lineage mysql:shopvn_app.users</code>",
        )
        return

    import os
    marquez_url = os.getenv("MARQUEZ_URL", "http://marquez:5000")

    if ":" in arg:
        namespace, name = arg.split(":", 1)
    else:
        # Auto-detect: try common patterns
        candidates = []
        if arg.startswith("raw_"):
            candidates.append(("postgres", f"warehouse.raw.{arg}"))
        if arg.startswith("stg_"):
            candidates.append(("postgres", f"warehouse.staging.{arg}"))
        if arg.startswith(("dim_", "fct_")):
            candidates.append(("postgres", f"warehouse.marts.{arg}"))
        if "." in arg:
            candidates.append(("postgres", arg))
        candidates.append(("mysql", f"shopvn_app.{arg}"))
        namespace, name = candidates[0] if candidates else ("postgres", arg)

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            r = await client.get(
                f"{marquez_url}/api/v1/lineage",
                params={"nodeId": f"dataset:{namespace}:{name}", "depth": 3},
            )
        if r.status_code != 200:
            await send_message(chat_id, f"⚠️ Dataset không tìm thấy: <code>{namespace}:{name}</code>")
            return
        data = r.json()
    except Exception as e:
        await send_message(chat_id, f"❌ Marquez query error: <code>{e}</code>")
        return

    # Parse graph → upstream/downstream
    nodes = {n["id"]: n for n in data.get("graph", [])}
    target_id = f"dataset:{namespace}:{name}"
    upstream, downstream = [], []
    if target_id in nodes:
        for u in nodes[target_id].get("inEdges", []):
            upstream.append(u["origin"])
        for u in nodes[target_id].get("outEdges", []):
            downstream.append(u["destination"])

    def _short(n_id):
        # dataset:postgres:warehouse.raw.raw_users → warehouse.raw.raw_users
        # job:gdpr:gdpr.forget_cascade → gdpr.forget_cascade
        parts = n_id.split(":", 2)
        return parts[-1] if len(parts) > 2 else n_id

    lines = [
        f"🔗 <b>Lineage:</b> <code>{namespace}:{name}</code>",
        "",
    ]
    if upstream:
        lines.append("<b>⬅️ Upstream:</b>")
        for u in upstream[:10]:
            lines.append(f"  • <code>{_short(u)}</code>")
    else:
        lines.append("<b>⬅️ Upstream:</b> (none)")

    lines.append("")
    if downstream:
        lines.append("<b>➡️ Downstream:</b>")
        for d in downstream[:10]:
            lines.append(f"  • <code>{_short(d)}</code>")
    else:
        lines.append("<b>➡️ Downstream:</b> (none)")

    lines.append("")
    lines.append(f"📊 <a href='http://localhost:3000'>Mở Marquez UI</a>")

    await send_message(chat_id, "\n".join(lines))


async def handle_status(chat_id: int) -> None:
    """Quick health check of ShopVN services."""
    results = []
    checks = [
        ("Airflow API", "http://airflow-webserver:8080/health"),
        ("Schema Registry", "http://schema-registry:8081/subjects"),
        ("Contract Registry", "http://contract-registry:8080/health"),
        ("Telegram Bridge", "http://telegram-bridge:8080/health"),
    ]
    async with httpx.AsyncClient(timeout=3.0) as client:
        for name, url in checks:
            try:
                r = await client.get(url)
                ok = 200 <= r.status_code < 400
                results.append(f"{'✅' if ok else '❌'} {name} — {r.status_code}")
            except Exception as e:
                results.append(f"❌ {name} — <code>{type(e).__name__}</code>")

    llm = llm_status()
    results.append(
        f"{'🤖' if llm['enabled'] else '🔇'} LLM (Gemini) — "
        f"{'enabled' if llm['enabled'] else 'disabled'}"
    )
    await send_message(chat_id, "<b>Service Status:</b>\n" + "\n".join(results))


# ============================================================
# Update router
# ============================================================

async def handle_update(update: dict) -> None:
    msg = update.get("message")
    if not msg:
        return

    chat = msg.get("chat", {})
    chat_id = chat.get("id")
    text = (msg.get("text") or "").strip()

    if chat_id is None or not text:
        return

    # Authorization: only respond to configured chat
    if ALLOWED_CHAT_ID and str(chat_id) != ALLOWED_CHAT_ID:
        log.warning("Unauthorized chat %s (msg: %s)", chat_id, text[:50])
        return

    log.info("From %s: %s", chat_id, text[:120])

    # Parse "/command rest"
    parts = text.split(maxsplit=1)
    command = parts[0].lower()
    arg = parts[1] if len(parts) > 1 else ""

    # Strip bot username suffix like /start@MyBot
    if "@" in command:
        command = command.split("@", 1)[0]

    handler_map = {
        "/start": lambda: handle_start(chat_id),
        "/help": lambda: handle_help(chat_id),
        "/list": lambda: handle_list(chat_id),
        "/runbook": lambda: handle_runbook(chat_id, arg),
        "/diagnose": lambda: handle_diagnose(chat_id, arg),
        "/status": lambda: handle_status(chat_id),
        "/lineage": lambda: handle_lineage(chat_id, arg),
    }
    handler = handler_map.get(command)

    if handler:
        await handler()
    else:
        # Treat non-command text as implicit /diagnose
        await handle_diagnose(chat_id, text)


# ============================================================
# Polling loop
# ============================================================

async def polling_loop():
    """Long-poll Telegram getUpdates indefinitely."""
    global _last_update_id
    log.info("Polling loop started (ENABLED=%s, CHAT_ID=%s)", ENABLED, ALLOWED_CHAT_ID or "any")

    # On startup, drain any existing updates to avoid replay
    if ENABLED:
        try:
            initial = await get_updates(offset=-1)
            if initial:
                _last_update_id = initial[-1]["update_id"] + 1
                log.info("Drained %d backlog updates, offset=%d", len(initial), _last_update_id)
        except Exception as e:
            log.error("Initial drain failed: %s", e)

    while True:
        try:
            updates = await get_updates(offset=_last_update_id)
            for upd in updates:
                _last_update_id = upd["update_id"] + 1
                try:
                    await handle_update(upd)
                except Exception as e:
                    log.exception("handle_update error: %s", e)
        except asyncio.CancelledError:
            log.info("Polling cancelled, exiting")
            return
        except Exception as e:
            log.exception("Polling iteration error: %s", e)
            await asyncio.sleep(5)


# ============================================================
# FastAPI lifecycle
# ============================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    global _polling_task
    if ENABLED:
        _polling_task = asyncio.create_task(polling_loop())
        log.info("Bot started, polling task spawned")
    else:
        log.warning("TELEGRAM_BOT_TOKEN not set, polling disabled")
    yield
    if _polling_task and not _polling_task.done():
        _polling_task.cancel()
        try:
            await _polling_task
        except asyncio.CancelledError:
            pass


app = FastAPI(title="ShopVN DataOps Bot", version="1.0.0", lifespan=lifespan)
instrument_fastapi(app)


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "bot_enabled": ENABLED,
        "polling_active": bool(_polling_task and not _polling_task.done()),
        "last_update_id": _last_update_id,
        "runbooks_count": len(RUNBOOKS),
        "llm": llm_status(),
    }


@app.get("/")
async def root():
    return {
        "service": "ShopVN DataOps Bot",
        "runbooks": list(RUNBOOKS.keys()),
        "endpoints": ["/health"],
    }
