# DataOps Bot — Luồng hoạt động chi tiết

Tài liệu này giải thích end-to-end mỗi message đi qua hệ thống như thế nào, từ
lúc user gõ trên Telegram tới khi nhận được reply. Dùng để onboard người mới
hoặc debug khi bot không trả lời.

## 1. Kiến trúc tổng quát

```
┌──────────────────────────┐
│  User trên Telegram app  │  Gõ /runbook schema_drift
└────────────┬─────────────┘
             │ (1) message
             ▼
┌──────────────────────────────────┐
│   Telegram Bot API (cloud)       │  Lưu message vào queue cho bot
│   api.telegram.org               │
└────────────┬─────────────────────┘
             │ (2) getUpdates response
             ▼
┌──────────────────────────────────────────────────┐
│  shopvn-dataops-bot (container port 8090)        │
│                                                  │
│  ┌────────────────────────────────────────────┐  │
│  │  Long-polling loop (asyncio task)          │  │
│  │  app.polling_loop()                        │  │  ← chạy nền liên tục
│  └─────────────┬──────────────────────────────┘  │
│                │                                 │
│                ▼                                 │
│  ┌────────────────────────────────────────────┐  │
│  │  app.handle_update(update_dict)            │  │
│  │   ├─ Auth check: chat_id == ALLOWED?       │  │
│  │   └─ Parse "/command rest"                 │  │
│  └─────────────┬──────────────────────────────┘  │
│                │                                 │
│        ┌───────┴───────┬──────────┬──────────┐  │
│        ▼               ▼          ▼          ▼  │
│  /runbook        /diagnose     /status    /help │
│        │               │          │          │  │
│        ▼               │          │          ▼  │
│  format_runbook()      │     httpx.get()   send │
│        │               │     4 services    msg  │
│        ▼               ▼                        │
│        │   match_runbook(text)                  │
│        │       ┌───┴───┐                        │
│        │       ▼       ▼                        │
│        │     matched   None                     │
│        │       │       │                        │
│        │       │       ▼                        │
│        │       │   diagnose_with_llm()          │
│        │       │       │                        │
│        │       │       ▼                        │
│        │       │   httpx → Gemini API           │
│        │       │       │                        │
│        ▼       ▼       ▼                        │
│  ┌────────────────────────────────────────────┐  │
│  │  send_message(chat_id, html_text)          │  │
│  └─────────────┬──────────────────────────────┘  │
└────────────────┼─────────────────────────────────┘
                 │ (3) POST sendMessage
                 ▼
       ┌──────────────────────┐
       │  Telegram Bot API    │ → push tới user
       └──────────────────────┘
```

## 2. Component breakdown

| File | Vai trò | LOC |
|---|---|---|
| [app.py](app.py) | Main service, FastAPI + asyncio polling, route commands | ~280 |
| [runbooks.py](runbooks.py) | 6 runbook templates + heuristic keyword matcher | ~220 |
| [llm_fallback.py](llm_fallback.py) | Gemini API wrapper (optional, free tier) | ~85 |
| [system_prompt.md](system_prompt.md) | System prompt cho Gemini, load 1 lần khi import | ~50 |
| [Dockerfile](Dockerfile) | Image build (python:3.11-slim + uvicorn) | 12 |
| [requirements.txt](requirements.txt) | fastapi, uvicorn, httpx — không cần openai/anthropic SDK | 3 |

**Không có dependency** trên `python-telegram-bot` hoặc `google-generativeai` library —
chỉ raw httpx calls. Lý do: keep dependency thin, dễ audit, không lock vendor SDK
nếu Telegram/Gemini đổi schema.

## 3. Startup sequence

```
docker compose up dataops-bot
        │
        ▼
container python:3.11-slim chạy:
    uvicorn app:app --host 0.0.0.0 --port 8080
        │
        ▼
FastAPI khởi tạo → gọi lifespan(app)
        │
        ▼
app.py:lifespan() spawn asyncio task: polling_loop()
        │
        ▼
polling_loop() lần đầu:
    1. Gọi get_updates(offset=-1) để drain backlog
       (tránh replay messages cũ user đã gửi khi bot offline)
    2. Set _last_update_id = last_seen + 1
    3. Vào while True: getUpdates(offset=_last_update_id, timeout=25)
        │
        ▼
ENABLED check (TELEGRAM_BOT_TOKEN set?)
    YES → polling chạy, log "Bot started, polling task spawned"
    NO  → polling skip, log "TELEGRAM_BOT_TOKEN not set, polling disabled"
         (FastAPI vẫn serve /health, dùng cho healthcheck)
```

Reference: [app.py:lifespan()](app.py) line ~250, [app.py:polling_loop()](app.py) line ~210.

## 4. Message handling — chi tiết từng bước

### 4.1. User gõ `/runbook schema_drift`

```
[T+0ms]   User type "/runbook schema_drift" + Send
[T+50ms]  Message lưu ở Telegram cloud
[T+1-25s] Bot's long-poll getUpdates() trả về với update mới
          (long-poll: bot gọi với timeout=25s, Telegram giữ connection
           cho tới khi có update HOẶC timeout)
[T+...]   Bot xử lý update:

──────────────────────────────────────────────────────────────
  polling_loop() iteration
  ───────────────────────
  updates = await get_updates(offset=_last_update_id)
  for upd in updates:
      _last_update_id = upd["update_id"] + 1   ← prevent replay
      await handle_update(upd)
──────────────────────────────────────────────────────────────

  handle_update(update_dict)
  ──────────────────────────
  msg = update_dict["message"]
  chat_id = msg["chat"]["id"]      → 5774959811
  text = msg["text"].strip()       → "/runbook schema_drift"

  # Authorization filter
  if ALLOWED_CHAT_ID and str(chat_id) != ALLOWED_CHAT_ID:
      log.warning("Unauthorized chat ...")
      return  # silent drop, không reply

  # Command parsing
  parts = text.split(maxsplit=1)   → ["/runbook", "schema_drift"]
  command = "/runbook"             → lowercase
  arg = "schema_drift"

  # Handle @BotName suffix
  if "@" in command:
      command = command.split("@", 1)[0]    # /runbook@MyBot → /runbook

  # Route
  handler_map = {"/start": ..., "/runbook": handle_runbook, ...}
  await handler_map["/runbook"](chat_id, arg)
──────────────────────────────────────────────────────────────

  handle_runbook(chat_id, arg)
  ────────────────────────────
  arg = "schema_drift".strip().lower()
  if arg not in RUNBOOKS:
      send_message(error + list_runbooks())
      return
  await send_message(chat_id, format_runbook("schema_drift"))
──────────────────────────────────────────────────────────────

  format_runbook("schema_drift")
  ──────────────────────────────
  rb = RUNBOOKS["schema_drift"]    → dict {title, symptoms, diagnose, fix, ref}
  lines = []
  - Append "<b>{title}</b>"
  - Append "<b>🔍 Triệu chứng:</b>" + bullet list
  - Append "<pre>" + html.escape(diagnose commands) + "</pre>"
    ← html.escape() QUAN TRỌNG vì commands có "<entity>", "<table>" v.v.
      Telegram HTML parser sẽ coi đó là invalid start tag và reject
      message với 400 Bad Request.
  - Append "<pre>" + html.escape(fix commands) + "</pre>"
  - Append "<b>Reference:</b> <code>{ref}</code>"
  return "\n".join(lines)
──────────────────────────────────────────────────────────────

  send_message(chat_id, text)
  ───────────────────────────
  POST https://api.telegram.org/bot<TOKEN>/sendMessage
  {
    "chat_id": 5774959811,
    "text": "<b>📖 Schema Drift...</b>",
    "parse_mode": "HTML",
    "disable_web_page_preview": true
  }
  → Telegram returns 200 OK
  → User sees formatted runbook trong chat
```

Reference: [app.py:handle_runbook()](app.py), [runbooks.py:format_runbook()](runbooks.py).

### 4.2. User gõ `/diagnose orders giảm 90% so với baseline`

```
handle_diagnose(chat_id, text)
──────────────────────────────
text = "orders giảm 90% so với baseline"

# Step 1: Heuristic keyword match (ZERO LLM cost)
matched = match_runbook(text)
    ↓
    runbooks.py:match_runbook()
    ────────────────────────────
    Loop qua KEYWORDS_TO_RUNBOOK = [
        (["schema", "drift", "validate_contracts", ...], "schema_drift"),
        (["sla", "freshness", ...], "sla_freshness_breach"),
        (["cdc", "debezium", "lag", ...], "cdc_lag_spike"),
        (["dbt", "not_null", ...], "dbt_test_fail"),
        ...
    ]
    Score = số keywords match trong text.
    Best score > 0 → trả runbook key.
    Else → None.

    Với "orders giảm 90%..." → không có keyword "schema/sla/cdc/dbt/ge/dag"
    → score = 0 → return None
    ↓
matched = None
    ↓
# Step 2: Fallback to Gemini LLM
await send_message(chat_id, "🤔 Không match runbook nào, thử hỏi Gemini...")
reply = await diagnose_with_llm(text)
    ↓
    llm_fallback.py:diagnose_with_llm()
    ────────────────────────────────────
    if not ENABLED:  # GEMINI_API_KEY empty
        return "🤖 LLM mode unavailable\nSet GEMINI_API_KEY..."

    payload = {
        "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},  ← từ .md file
        "contents": [{"role": "user", "parts": [{"text": user_text}]}],
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 800}
    }
    POST https://generativelanguage.googleapis.com/v1beta/models/
         gemini-2.5-flash-lite:generateContent?key=<API_KEY>

    → 200: parse response.candidates[0].content.parts[*].text
    → 429: quota exceeded, trả error message
    → timeout (30s): trả timeout message
    ↓
await send_message(chat_id, "🤖 <b>Gemini diagnose:</b>\n\n" + reply)
```

Reference: [app.py:handle_diagnose()](app.py), [llm_fallback.py:diagnose_with_llm()](llm_fallback.py).

### 4.3. User gõ `/diagnose validate_contracts failed: column discount_pct drift`

```
match_runbook("validate_contracts failed: column discount_pct drift")
    ↓
KEYWORDS_TO_RUNBOOK lookup:
    - ["schema", "drift", "validate_contracts", "không có trong contract"] → schema_drift
      → matches "drift" + "validate_contracts" = score 2
    - Other keys → score 0
    ↓
best_key = "schema_drift", best_score = 2
    ↓
return "schema_drift"
    ↓
prefix = "✅ Matched runbook <code>schema_drift</code> từ keywords.\n\n"
await send_message(chat_id, prefix + format_runbook("schema_drift"))

⚡ ZERO LLM call. Pure Python, < 10ms.
```

### 4.4. User gõ `/status`

```
handle_status(chat_id)
──────────────────────
checks = [
    ("Airflow API",       "http://airflow-webserver:8080/health"),
    ("Schema Registry",   "http://schema-registry:8081/subjects"),
    ("Contract Registry", "http://contract-registry:8080/health"),
    ("Telegram Bridge",   "http://telegram-bridge:8080/health"),
]
async with httpx.AsyncClient(timeout=3.0):
    for name, url in checks:
        try:
            r = await client.get(url)
            results.append("✅ {name} — {status_code}")
        except Exception as e:
            results.append("❌ {name} — {error_type}")

llm = llm_status()  → {"enabled": bool, "model": ..., "prompt_loaded": ...}

→ Send composite message với 4 service statuses + 1 LLM status
```

Lưu ý: URLs dùng **internal docker network hostnames** (`airflow-webserver`,
không phải `localhost`) vì bot chạy trong container, cần resolve qua docker DNS.

Reference: [app.py:handle_status()](app.py).

## 5. Authorization model

```
TELEGRAM_CHAT_ID=5774959811 (set trong .env)
          ↓
ALLOWED_CHAT_ID = "5774959811" (string)
          ↓
Mỗi update tới:
    if ALLOWED_CHAT_ID and str(chat_id) != ALLOWED_CHAT_ID:
        log.warning("Unauthorized chat %s", chat_id)
        return  # silent drop

→ Bot KHÔNG reply nếu không phải chat_id được cấu hình
→ Người lạ add bot vào group khác sẽ không nhận response
```

Để mở rộng cho team (multi-chat): đổi `ALLOWED_CHAT_IDS` thành list (CSV trong env)
và check `str(chat_id) in ALLOWED_LIST`.

## 6. Coexistence với telegram_bridge

Cùng dùng `TELEGRAM_BOT_TOKEN`, không xung đột vì:

| Service | Direction | Telegram API call |
|---|---|---|
| `monitoring/telegram_bridge` | **Outbound only** | POST `/sendMessage` (request-driven) |
| `services/dataops_bot` | **Inbound + outbound** | GET `/getUpdates` (long-poll) + POST `/sendMessage` |

Telegram cho phép **multiple `sendMessage` callers** với cùng token (just API calls),
nhưng **chỉ một entity được poll `getUpdates`** tại một thời điểm. Vì bridge **không
poll**, không có conflict.

**Nếu lỡ set webhook lên bot** (vd: trước đây dùng webhook mode), polling sẽ fail.
Check bằng:
```bash
curl https://api.telegram.org/bot<TOKEN>/getWebhookInfo
# "url" phải rỗng. Nếu không, xoá: deleteWebhook
```

## 7. Failure modes & graceful degradation

| Failure | Behavior |
|---|---|
| `TELEGRAM_BOT_TOKEN` empty | Polling không chạy. FastAPI `/health` trả `bot_enabled: false`. Bot vẫn alive, log mỗi message ra stdout. |
| `GEMINI_API_KEY` empty | `/diagnose` chỉ chạy heuristic runbook. Khi không match → reply "LLM mode unavailable". Runbooks 100% hoạt động. |
| Gemini quota exceeded (429) | Trả error message rõ ràng. Không crash. User có thể thử lại sau / dùng `/runbook` thay thế. |
| Telegram API down | `get_updates` httpx exception → log + sleep 5s + retry. Không restart container. |
| Invalid HTML trong message | `sendMessage` trả 400. Log error. **Không retry** (sẽ fail lại). User cần thấy lỗi để fix code. |
| Container crash | `restart: unless-stopped` trong docker-compose → tự khởi động lại. |
| Backlog updates khi bot offline | Khi start, drain bằng `get_updates(offset=-1)` để bỏ qua, tránh spam reply cho messages cũ. |

## 8. Sequence diagram: full /diagnose (no match → Gemini)

```
User               Telegram API       dataops-bot         Gemini API
 │                       │                  │                  │
 │ "/diagnose orders     │                  │                  │
 │  giảm 90%"            │                  │                  │
 ├──────────────────────▶│                  │                  │
 │                       │ getUpdates       │                  │
 │                       │ (long-poll 25s)  │                  │
 │                       │◀─────────────────┤                  │
 │                       │   200 OK [msg]   │                  │
 │                       ├─────────────────▶│                  │
 │                       │                  │                  │
 │                       │   match_runbook()│                  │
 │                       │   → None         │                  │
 │                       │                  │                  │
 │                       │   sendMessage    │                  │
 │                       │   "🤔 thử Gemini"│                  │
 │                       │◀─────────────────┤                  │
 │ ◀─────────────────────┤   200 OK         │                  │
 │                       │                  │                  │
 │                       │                  │ generateContent  │
 │                       │                  ├─────────────────▶│
 │                       │                  │   {system_prompt,│
 │                       │                  │    user_text}    │
 │                       │                  │                  │
 │                       │                  │◀─────────────────┤
 │                       │                  │ 200 OK           │
 │                       │                  │ {candidates:[...]}│
 │                       │                  │                  │
 │                       │   sendMessage    │                  │
 │                       │   "🤖 Gemini..." │                  │
 │                       │◀─────────────────┤                  │
 │ ◀─────────────────────┤   200 OK         │                  │
 │                       │                  │                  │
```

## 9. Debugging cheatsheet

```bash
# Bot health
curl http://localhost:8090/health

# Container logs real-time
docker logs -f shopvn-dataops-bot

# Check polling đang chạy?
docker logs shopvn-dataops-bot --tail 100 | grep "getUpdates"
# Phải thấy mới mỗi ~25s

# Verify Gemini key
curl "https://generativelanguage.googleapis.com/v1beta/models?key=$GEMINI_API_KEY" | jq

# Verify webhook đã clear (BẮT BUỘC để polling chạy)
curl "https://api.telegram.org/bot$TELEGRAM_BOT_TOKEN/getWebhookInfo"
# url phải = ""

# Force-clear webhook nếu có
curl "https://api.telegram.org/bot$TELEGRAM_BOT_TOKEN/deleteWebhook"

# Restart bot only
docker compose restart dataops-bot

# Bot không reply? Check:
docker logs shopvn-dataops-bot | grep "From "    # Có nhận message không?
docker logs shopvn-dataops-bot | grep "ERROR"    # sendMessage fail?

# Common error: "can't parse entities" → HTML không escape đúng
# Fix: kiểm tra runbooks.py:format_runbook() có html.escape() chưa
```

## 10. Performance characteristics

| Operation | Latency | Cost |
|---|---|---|
| `/list`, `/runbook X` (cached) | < 50ms | $0 |
| `/diagnose <matched keyword>` | < 100ms (Python only) | $0 |
| `/diagnose <unmatched>` → Gemini | 1-3s (1 LLM call) | Free tier |
| `/status` (4 health checks) | 100-500ms (parallel HTTP) | $0 |
| Polling overhead | 1 HTTP req mỗi 25s | $0 |
| Memory (idle) | ~80 MB | $0 |
| Memory (peak) | ~150 MB | $0 |

Gemini free tier (`gemini-2.5-flash-lite`):
- 15 req/min, 1500 req/day
- Đủ cho demo (~1 incident/phút max). Real prod cần upgrade hoặc switch model.
