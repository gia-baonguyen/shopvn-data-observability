# Setup các Features Mới (V2)

> Phiên bản này thêm 3 features lớn vào project ShopVN:
> 1. **Real Great Expectations** (thay inline pandas check)
> 2. **Kafka source** với validate streaming events
> 3. **Telegram alerting** (thay webhook placeholder)

---

## ⚠️ Lưu ý trước khi setup

Vì có nhiều thay đổi (thêm 2 containers, đổi DAG, thêm bảng `raw_events`), **bạn cần reset volume** để init scripts chạy lại:

```bash
docker compose down -v   # ⚠️ Xóa data hiện tại
```

Nếu KHÔNG muốn mất data, có thể tự apply manual:
```bash
docker compose exec postgres psql -U postgres -d warehouse -f /docker-entrypoint-initdb.d/03-events-table.sql
```

---

## 📋 Tổng quan thay đổi

### Containers MỚI

| Service | Image | Port | Mục đích |
|---------|-------|------|----------|
| **kafka** | bitnami/kafka:3.6 | 9092 (host), 9094 (internal) | Message broker KRaft mode |
| **kafka-init** | bitnami/kafka:3.6 | - | Tạo topic `shopvn.events` |
| **telegram-bridge** | Custom (FastAPI) | 8088 | Webhook → Telegram Bot |

### Files MỚI

```
postgres/init/03-events-table.sql        ← Thêm raw.raw_events
data_generator/kafka_producer.py         ← Sinh events vào Kafka
data_generator/kafka_consumer.py         ← Consume → INSERT raw_events
great_expectations/runner.py             ← Real GE programmatic runner
great_expectations/expectations/raw_events_suite.json  ← Suite cho events
monitoring/telegram_bridge/
  ├── Dockerfile
  ├── requirements.txt
  └── app.py                             ← FastAPI service
SETUP_NEW_FEATURES.md                    ← File này
```

### Files MODIFIED

```
docker-compose.yml      ← Thêm 3 services (kafka, kafka-init, telegram-bridge)
                        ← Thêm deps: kafka-python, requests
airflow/dags/etl_daily_orders.py
                        ← +1 task (consume_kafka_events)
                        ← Replace inline GE bằng real GE runner
                        ← Thêm on_failure_callback → Telegram
monitoring/alertmanager/alertmanager.yml
                        ← Route mọi alert qua telegram-bridge
great_expectations/checkpoints/daily_checkpoint.yml
                        ← Thêm raw_events validation
.env.example            ← Thêm TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
Makefile                ← Thêm targets: kafka-*, telegram-*, ge-events
```

---

## 🚀 Setup từ A-Z

### Bước 1: Tạo Telegram Bot

#### 1.1 Tạo bot qua BotFather

1. Mở Telegram, search `@BotFather`
2. Gõ `/newbot`
3. Đặt tên hiển thị (ví dụ: "ShopVN Alerts")
4. Đặt username (phải kết thúc `bot`, ví dụ: `shopvn_alerts_bot`)
5. BotFather sẽ trả về **bot token** dạng `123456789:ABCdefGhIJKlmNoPQRsTuVwXyZ`
6. Copy token này — KHÔNG share công khai

#### 1.2 Lấy Chat ID

**Option A — Chat trực tiếp với bot**:

1. Search bot vừa tạo trong Telegram
2. Click **Start**, gửi 1 tin nhắn bất kỳ (vd: "hello")
3. Mở browser URL:
   ```
   https://api.telegram.org/bot<YOUR_BOT_TOKEN>/getUpdates
   ```
4. Tìm trong JSON: `"chat":{"id": 123456789, ...}`
5. Copy số `id` đó

**Option B — Add vào group**:

1. Tạo group Telegram (vd: "ShopVN Data Alerts")
2. Add bot vào group
3. Gửi 1 tin nhắn `@your_bot_name hello`
4. Lấy chat_id qua `getUpdates` (sẽ là số ÂM, vd `-987654321`)

#### 1.3 Điền vào .env

```bash
# Copy template
cp .env.example .env

# Sửa .env:
TELEGRAM_BOT_TOKEN=123456789:ABCdefGhIJKlmNoPQRsTuVwXyZ
TELEGRAM_CHAT_ID=123456789
```

⚠️ **Quan trọng**: KHÔNG commit file `.env` lên git (đã có trong `.gitignore`).

---

### Bước 2: Reset & Start Stack

```bash
# Xóa volumes cũ (vì init script mới cần chạy lại)
docker compose down -v

# Start tất cả services (sẽ build telegram-bridge lần đầu)
docker compose up -d --build
```

⏱️ **Mất 5-10 phút** vì:
- Build telegram-bridge image (lần đầu)
- Pull Kafka image
- Airflow pip install thêm `kafka-python` và `requests`

### Bước 3: Verify services

```bash
docker compose ps
```

Phải thấy **13 containers** Up (10 cũ + 3 mới: kafka, kafka-init, telegram-bridge).

`kafka-init` sẽ "Exited" (đã tạo topic xong).

### Bước 4: Test Telegram

```bash
# Health check
curl http://localhost:8088/health

# Output mong đợi:
# {"status": "ok", "telegram_configured": true}
```

Nếu `telegram_configured: false` → check `.env` đã set đúng chưa.

```bash
# Gửi test message
make telegram-test
```

→ Bạn sẽ thấy tin nhắn trong Telegram trong vài giây.

❌ **Nếu không thấy tin nhắn**:
```bash
# Check logs bridge
docker compose logs telegram-bridge

# Phổ biến: token sai, chat_id sai, bot chưa add vào chat
```

### Bước 5: Verify Kafka

```bash
# List topics
make kafka-topics

# Phải thấy: shopvn.events
```

```bash
# Describe topic
make kafka-describe
```

### Bước 6: Sinh events + Consume

```bash
# Sinh 1000 events
make kafka-produce

# Output:
#   Sent 100/1000
#   Sent 200/1000
#   ...
#   [✓] Done. Sent 1000 events to topic 'shopvn.events'.

# Consume vào PostgreSQL
make kafka-consume

# Output:
#   Batch insert: 500
#   Batch insert: 500
#   [✓] Total events inserted: 1000

# Verify
make kafka-events-count
```

### Bước 7: Seed batch data (như cũ)

```bash
make seed
# 1000 users + 200 products + 15000 orders
```

### Bước 8: Test Real GE Runner

```bash
# Chạy 3 suites
make ge-check

# Output mong đợi (tất cả pass):
# ============================================================
#   Running suite: stg_orders_suite
#   Target: raw.raw_orders
# ============================================================
# ✅ stg_orders_suite: 13/13 expectations passed
#
# ... (stg_users_suite, raw_events_suite)
#
# FINAL SUMMARY
#   ✅ stg_orders_suite
#   ✅ stg_users_suite
#   ✅ raw_events_suite
```

### Bước 9: Trigger DAG end-to-end

```bash
make pipeline

# Mở http://localhost:8082 — theo dõi 8 tasks:
# 1. generate_data         ← sinh orders
# 2. consume_kafka_events  ← consume kafka → raw_events  [SONG SONG]
# 3. dbt_run_staging
# 4. dbt_test_staging
# 5. dbt_run_marts
# 6. dbt_test_marts
# 7. ge_validate           ← real GE (3 suites)
# 8. log_success           ← notify Telegram
```

Khi DAG xong → bạn sẽ nhận **tin nhắn Telegram** "✅ Pipeline completed".

---

## 🧪 Test scenarios

### Scenario 1: Telegram alert khi task fail

Force fail task để test:
```bash
# Inject NULL → ge_validate sẽ fail
docker exec shopvn-postgres psql -U postgres -d warehouse -c "
UPDATE raw.raw_orders SET amount = NULL
WHERE ctid IN (SELECT ctid FROM raw.raw_orders ORDER BY RANDOM() LIMIT 3000);
"

# Trigger DAG
make pipeline
```

→ Khi `ge_validate` fail, bạn nhận tin nhắn Telegram:
```
❌ Airflow FAILED
DAG: etl_daily_orders
Task: ge_validate
Run: manual__2026-06-16T...
Message: Task ge_validate failed in DAG etl_daily_orders
📜 View logs
```

### Scenario 2: Kafka events bị invalid

Test semantic drift trên Kafka:
```bash
# Sinh events với type lạ
docker exec shopvn-airflow-scheduler python -c "
from kafka import KafkaProducer
import json, uuid
from datetime import datetime
p = KafkaProducer(bootstrap_servers='kafka:9094',
                  value_serializer=lambda v: json.dumps(v).encode())
for _ in range(20):
    p.send('shopvn.events', value={
        'event_id': str(uuid.uuid4()),
        'event_type': 'mysterious_new_event',  # ← Không nằm trong accepted set
        'user_id': 123, 'event_time': datetime.utcnow().isoformat()
    })
p.flush()
print('Sent 20 invalid events')
"

# Consume
make kafka-consume

# Run GE
make ge-events

# Output:
# ❌ raw_events_suite: 9/11 expectations passed
#   Failed expectations:
#     • [event_type] expect_column_values_to_be_in_set
#       Expected: {'column': 'event_type', 'value_set': [...10 values...]}
#       Observed: ['mysterious_new_event']
```

### Scenario 3: Continuous Kafka streaming

```bash
# Terminal 1: Stream events liên tục
make kafka-stream

# Terminal 2: Trigger DAG nhiều lần
make pipeline
# DAG consume + validate batch mỗi lần chạy
```

---

## 🐛 Troubleshooting

### "Telegram bridge fail to build"

Check Dockerfile + requirements.txt OK. Rebuild:
```bash
docker compose build --no-cache telegram-bridge
docker compose up -d telegram-bridge
```

### "Kafka container restarting"

Check logs:
```bash
docker compose logs kafka
```

Lỗi phổ biến:
- **`KAFKA_CFG_NODE_ID` conflict**: xóa volume `kafka_data` → `docker volume rm project_kafka_data`
- **Port 9092 đã dùng**: đổi port mapping trong docker-compose.yml

### "kafka-init exited code 1"

```bash
docker compose logs kafka-init
```

Thường là Kafka chưa ready khi init chạy. Re-run:
```bash
docker compose up -d kafka-init
```

### "ge runner ERROR No module named 'great_expectations'"

Airflow chưa cài xong deps. Đợi 5-10 phút sau khi `docker compose up`.
Check:
```bash
docker compose exec airflow-scheduler pip list | grep great-expectations
```

### "Telegram message không đến"

1. Check token đúng: `make telegram-health` → `telegram_configured: true`
2. Check chat_id đúng (số dương cho 1-1, ÂM cho group)
3. Đảm bảo bot **đã được add vào chat/group**
4. Test gửi thủ công:
   ```bash
   curl -X POST "https://api.telegram.org/bot<TOKEN>/sendMessage" \
       -d "chat_id=<ID>&text=hello"
   ```

### "DAG bị stuck ở consume_kafka_events"

Kafka có thể không có message. Task có `--timeout 20` (đợi 20s) rồi exit. Nếu vẫn stuck > 30s:
```bash
docker compose logs kafka | tail -20
```

---

## 📊 Architecture mới

```
┌─────────────────────────────────────────────────────────────────┐
│ Producers                                                        │
│ ┌────────────────────┐    ┌──────────────────────────────────┐  │
│ │ faker_shopvn.py    │    │ kafka_producer.py                │  │
│ │ (batch, daily)     │    │ (streaming events)               │  │
│ └─────────┬──────────┘    └─────────────┬────────────────────┘  │
└───────────┼─────────────────────────────┼───────────────────────┘
            │ INSERT                       │ produce
            ▼                              ▼
┌─────────────────────┐         ┌──────────────────────────┐
│ PostgreSQL          │         │ Kafka                    │
│ raw.raw_orders/     │         │ Topic: shopvn.events     │
│     raw_users/      │         │ (3 partitions)           │
│     raw_products    │         │                          │
└─────────┬───────────┘         └─────────────┬────────────┘
          │                                   │ consume (Airflow task)
          │                                   ▼
          │                       ┌────────────────────────┐
          │                       │ kafka_consumer.py       │
          │                       │ → INSERT raw.raw_events │
          │                       └─────────────┬──────────┘
          │                                     │
          ▼                                     ▼
┌──────────────────────────────────────────────────────────┐
│ Airflow DAG: etl_daily_orders                            │
│   1. generate_data        2. consume_kafka_events        │
│   3-6. dbt run/test                                       │
│   7. ge_validate (REAL GE — 3 suites)                    │
│   8. log_success + notify Telegram                        │
└───────────────────┬──────────────────────────────────────┘
                    │ on_failure / on_success
                    ▼
        ┌────────────────────────┐
        │ Telegram Bridge (8088) │ ◄──── Alertmanager
        │ FastAPI service        │       (webhook)
        └─────────┬──────────────┘
                  │ HTTP POST
                  ▼
        ┌────────────────────────┐
        │ Telegram Bot API        │
        │ (bot token + chat_id)   │
        └─────────┬───────────────┘
                  │
                  ▼
        ┌────────────────────────┐
        │ YOUR PHONE 📱          │
        └────────────────────────┘
```

---

## 📚 Reading order tài liệu

1. **HUONG_DAN_HOC_PROJECT.md** — Concepts (Kafka, GE)
2. **HUONG_DAN_CHAY_PROJECT.md** — Chạy project A-Z
3. **SETUP_NEW_FEATURES.md** ← Bạn đang đọc (V2 features)
4. **HUONG_DAN_FILE_BY_FILE.md** — Reference per-file (chưa update cho V2)
5. **docs/RUNTIME_NOTES.md** — Troubleshooting

---

## ⚠️ Known limitations & Next steps

- **Kafka consumer offset**: Group `shopvn-warehouse-consumer` giữ offset. Reset:
  ```bash
  docker compose exec kafka kafka-consumer-groups.sh \
      --bootstrap-server kafka:9094 --delete --group shopvn-warehouse-consumer
  ```
- **GE Data Docs HTML chưa enabled**: cần setup `uncommitted/` folder đầy đủ
- **Telegram rate limit**: ~30 msg/s. Spam alerts sẽ bị throttle
- **Producer/Consumer không có schema registry**: dùng JSON raw → schema drift dễ xảy ra. V3 có thể add Avro + Schema Registry

---

*V2 — Updated: 2026-06-16*
