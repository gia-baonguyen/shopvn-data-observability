"""
============================================================
LLM Fallback — Google Gemini 1.5 Flash (free tier)
============================================================
Gọi Gemini khi runbook không match được intent của user.
Free tier: 15 req/min, 1500 req/day, không cần credit card.

Get API key: https://aistudio.google.com/apikey

Set env: GEMINI_API_KEY=...
Nếu không set → fallback trả về message "LLM mode unavailable".
============================================================
"""

import os
from pathlib import Path
from typing import Optional

import httpx

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite").strip()
GEMINI_ENDPOINT = (
    f"https://generativelanguage.googleapis.com/v1beta/models/"
    f"{GEMINI_MODEL}:generateContent"
)

ENABLED = bool(GEMINI_API_KEY)


# ============================================================
# Load system prompt once at import
# ============================================================
_PROMPT_PATH = Path(__file__).parent / "system_prompt.md"
SYSTEM_PROMPT = _PROMPT_PATH.read_text(encoding="utf-8") if _PROMPT_PATH.exists() else ""


# ============================================================
# Public API
# ============================================================

async def diagnose_with_llm(user_text: str) -> str:
    """Gọi Gemini → trả về HTML message cho Telegram.

    Trả về string đã format sẵn (HTML), caller chỉ cần send.
    Nếu LLM disabled hoặc lỗi → trả về fallback message.
    """
    if not ENABLED:
        return (
            "🤖 <b>LLM mode unavailable</b>\n\n"
            "Set <code>GEMINI_API_KEY</code> trong <code>.env</code> để enable.\n"
            "Free key: https://aistudio.google.com/apikey\n\n"
            "Trong khi đó, thử <code>/list</code> để xem runbook templates."
        )

    payload = {
        "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [
            {"role": "user", "parts": [{"text": user_text}]}
        ],
        "generationConfig": {
            "temperature": 0.2,
            "maxOutputTokens": 800,
        },
    }

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            r = await client.post(
                GEMINI_ENDPOINT,
                params={"key": GEMINI_API_KEY},
                json=payload,
            )
        if r.status_code != 200:
            return (
                f"⚠️ Gemini API error ({r.status_code}):\n"
                f"<pre>{r.text[:500]}</pre>"
            )
        data = r.json()
        candidates = data.get("candidates", [])
        if not candidates:
            return "⚠️ Gemini không trả về kết quả nào."
        parts = candidates[0].get("content", {}).get("parts", [])
        text = "".join(p.get("text", "") for p in parts).strip()
        if not text:
            return "⚠️ Gemini trả về empty response."
        return f"🤖 <b>Gemini diagnose:</b>\n\n{text}"
    except httpx.TimeoutException:
        return "⏱️ Gemini timeout sau 30s. Thử lại hoặc dùng /runbook."
    except Exception as e:
        return f"⚠️ LLM error: <code>{type(e).__name__}: {e}</code>"


def llm_status() -> dict:
    return {
        "enabled": ENABLED,
        "model": GEMINI_MODEL if ENABLED else None,
        "prompt_loaded": bool(SYSTEM_PROMPT),
        "prompt_length": len(SYSTEM_PROMPT),
    }
