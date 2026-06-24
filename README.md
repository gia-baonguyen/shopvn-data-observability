# ShopVN — Data Observability & Quality Platform

> Production-grade data platform với observability, lineage, và quality monitoring.
> Built for learning by a fresher, designed like a senior would.

> ✅ **Tested & Verified** — Đã chạy E2E thành công. Xem [docs/RUNTIME_NOTES.md](docs/RUNTIME_NOTES.md) cho 10 issues + fixes phát hiện khi chạy thực tế.

[![Stack](https://img.shields.io/badge/stack-Airflow%20%7C%20dbt%20%7C%20Marquez%20%7C%20Prometheus-blue)]()
[![License](https://img.shields.io/badge/license-MIT-green)]()

---

## 🎯 Project là gì?

Platform end-to-end mô phỏng **data warehouse cho 1 công ty e-commerce (ShopVN)** với đầy đủ:

- **ETL pipeline** chạy mỗi đêm (Airflow)
- **Data transformation** modular (dbt)
- **Data quality testing** (Great Expectations + dbt tests)
- **Data lineage tracking** (OpenLineage + Marquez)
- **Metrics + dashboards** (Prometheus + Grafana)
- **Alerting** (Alertmanager → Slack)
- **Chaos testing** để verify observability

Tất cả chạy bằng **Docker Compose** — 1 lệnh start.

---

## 🏗️ Kiến trúc

```
┌─────────────────────────────────────────────────────────────┐
│  Source (mô phỏng)                                          │
│  Python Faker → raw schemas in PostgreSQL                   │
└──────────────────────────┬──────────────────────────────────┘
                           ▼
┌─────────────────────────────────────────────────────────────┐
│  Tầng 1: Orchestration                                      │
│  Apache Airflow (lên lịch + điều phối DAGs)                 │
└──────────────────────────┬──────────────────────────────────┘
                           ▼
┌─────────────────────────────────────────────────────────────┐
│  Tầng 2: Storage + Transform                                │
│  PostgreSQL (warehouse) + dbt (transformation)              │
│  raw → staging → marts (medallion architecture)             │
└──────────────────────────┬──────────────────────────────────┘
                           ▼
┌─────────────────────────────────────────────────────────────┐
│  Tầng 3: Observability                                      │
│  • Great Expectations: data quality checks                  │
│  • OpenLineage + Marquez: lineage tracking                  │
│  • dbt tests: schema + business rules                       │
└──────────────────────────┬──────────────────────────────────┘
                           ▼
┌─────────────────────────────────────────────────────────────┐
│  Tầng 4: Monitoring + Alerting                              │
│  Prometheus → Grafana → Alertmanager → Slack                │
└─────────────────────────────────────────────────────────────┘
```

Xem giải thích chi tiết: [HUONG_DAN_HOC_PROJECT.md](./HUONG_DAN_HOC_PROJECT.md)

---

## 📦 Stack

| Component | Tool | Vai trò |
|-----------|------|---------|
| Orchestration | Apache Airflow 2.8 | Lên lịch, điều phối |
| Warehouse | PostgreSQL 15 | Lưu trữ data |
| Transformation | dbt 1.7 | SQL transformations |
| Quality | Great Expectations 0.18 | Data quality tests |
| Quality+ | dbt tests + dbt_expectations | Schema + business tests |
| Lineage | OpenLineage + Marquez 0.45 | Track data flow |
| Metrics | Prometheus 2.49 | Time-series database |
| Visualization | Grafana 10.3 | Dashboards |
| Alerting | Alertmanager 0.26 | Alert routing |
| Container | Docker Compose | Orchestrate services |

---

## 🚀 Quick Start

### Yêu cầu

- Docker Desktop (Windows/Mac/Linux)
- 8GB RAM trở lên
- 10GB disk free
- Python 3.10+ (cho chaos scripts chạy ngoài container)

### Step 1: Clone & cấu hình

```bash
git clone <repo-url> shopvn
cd shopvn

# Sao chép env template
cp .env.example .env
```

### Step 2: Khởi động stack

```bash
make up

# Hoặc dùng docker compose trực tiếp:
docker compose up -d
```

**Chờ ~60 giây** để Airflow init xong. Kiểm tra:

```bash
make ps
```

### Step 3: Seed dữ liệu ban đầu

```bash
make seed
```

Hoặc trigger DAG `initial_seed` từ Airflow UI tại http://localhost:8082.

### Step 4: Cài dbt packages

```bash
make dbt-deps
```

### Step 5: Chạy pipeline lần đầu

```bash
make pipeline
```

Hoặc trigger DAG `etl_daily_orders` từ Airflow UI.

### Step 6: Mở dashboards

```bash
make urls
```

Output:
```
Airflow         http://localhost:8082   (admin/admin)
Marquez (UI)    http://localhost:3000
Prometheus      http://localhost:9090
Grafana         http://localhost:3030   (admin/admin)
Alertmanager    http://localhost:9093
```

---

## 📁 Cấu trúc thư mục

```
shopvn/
├── README.md                       # File này
├── HUONG_DAN_HOC_PROJECT.md        # Tài liệu học tập (cho fresher)
├── docker-compose.yml              # Định nghĩa tất cả services
├── Makefile                        # Common commands
├── .env.example                    # Template env vars
│
├── postgres/init/                  # PostgreSQL init scripts
│   ├── 01-create-databases.sh
│   └── 02-warehouse-schemas.sql
│
├── data_generator/                 # Python Faker scripts
│   ├── faker_shopvn.py             # Seed lịch sử
│   └── daily_increment.py          # Sinh data hàng ngày
│
├── airflow/
│   ├── dags/
│   │   ├── etl_daily_orders.py     # Pipeline chính
│   │   └── initial_seed.py         # Seed DAG
│   ├── logs/                       # Logs (auto-generated)
│   ├── plugins/
│   └── config/
│
├── dbt/
│   ├── dbt_project.yml
│   ├── profiles.yml
│   ├── packages.yml
│   ├── models/
│   │   ├── staging/                # Silver layer
│   │   │   ├── stg_users.sql
│   │   │   ├── stg_products.sql
│   │   │   ├── stg_orders.sql
│   │   │   ├── sources.yml
│   │   │   └── schema.yml
│   │   └── marts/                  # Gold layer
│   │       ├── dim_users.sql
│   │       ├── fct_orders.sql
│   │       ├── mart_revenue_daily.sql
│   │       └── schema.yml
│   ├── tests/                      # Custom tests
│   │   └── revenue_within_3_sigma.sql
│   ├── seeds/
│   └── macros/
│
├── great_expectations/
│   ├── great_expectations.yml
│   ├── expectations/
│   │   ├── stg_orders_suite.json
│   │   └── stg_users_suite.json
│   └── checkpoints/
│       └── daily_checkpoint.yml
│
├── monitoring/
│   ├── prometheus/
│   │   ├── prometheus.yml          # Config
│   │   └── rules.yml               # Alert rules
│   ├── grafana/
│   │   ├── dashboards/
│   │   │   └── data_health.json
│   │   └── provisioning/
│   └── alertmanager/
│       └── alertmanager.yml
│
├── scripts/
│   └── chaos_monkey.py             # Inject failures
│
└── docs/                           # Additional docs
```

---

## 🎬 Demo Scenarios

### Demo 1: Pipeline thành công

```bash
make pipeline
```

Xem ở Airflow UI: tất cả tasks xanh.

Xem lineage ở Marquez UI: graph từ raw → staging → marts.

### Demo 2: Inject lỗi (chaos testing)

```bash
# Scenario 1: Drop 5% rows
make chaos-drop

# Wait pipeline next run, observe alerts
make pipeline

# Check Airflow logs — Great Expectations sẽ FAIL
```

Các scenarios khác:

```bash
make chaos-null      # NULL injection
make chaos-drift     # Schema drift (add column)
make chaos-semantic  # Semantic drift (new enum value)
```

### Demo 3: Lineage exploration

1. Mở Marquez UI: http://localhost:3000
2. Tìm `mart_revenue_daily`
3. Click → xem upstream/downstream graph
4. Trace ngược về source `raw_orders`

### Demo 4: Quality dashboard

1. Mở Grafana: http://localhost:3030 (admin/admin)
2. Vào folder "ShopVN"
3. Mở "Data Health Overview"
4. Xem row count, freshness, anomalies

---

## 🧪 Testing

### dbt tests

```bash
make dbt-test
```

Run cụ thể:
```bash
docker compose exec dbt dbt test --select stg_orders
```

### Great Expectations

```bash
make ge-check
```

Xem Data Docs HTML:
```bash
# File HTML auto-sinh tại great_expectations/uncommitted/data_docs/
```

---

## 🔧 Common Commands

```bash
make help            # Show all commands
make up              # Start stack
make down            # Stop stack
make ps              # List containers
make logs            # Tail all logs
make urls            # Print service URLs
make seed            # Seed initial data
make pipeline        # Trigger ETL
make dbt-run         # Run dbt models
make dbt-test        # Run dbt tests
make ge-check        # Run GE checkpoint
make chaos-list      # List chaos scenarios
make clean           # Remove everything (DESTRUCTIVE)
```

---

## 📊 Data Model

### Source (raw schema)

- `raw_users` — User profiles
- `raw_products` — Product catalog
- `raw_orders` — Order transactions

### Staging (silver layer — dbt)

- `stg_users` — Cleaned users (lowercase email, valid format)
- `stg_products` — Products with price > 0
- `stg_orders` — Filtered orders (amount > 0)

### Marts (gold layer — dbt)

- `dim_users` — User dimension với lifetime stats
- `fct_orders` — Order fact table với enrichment
- `mart_revenue_daily` — Daily revenue by country/tier/category

---

## 🛡️ Quality Checks Coverage

| Bảng | dbt Tests | Great Expectations | Total |
|------|-----------|---------------------|-------|
| stg_users | 4 | 6 | 10 |
| stg_products | 3 | - | 3 |
| stg_orders | 7 | 12 | 19 |
| dim_users | 4 | - | 4 |
| fct_orders | 4 | - | 4 |
| mart_revenue_daily | 4 | - | 4 |

---

## 🚨 Troubleshooting

### Airflow không start được

```bash
# Check logs
docker compose logs airflow-init
docker compose logs airflow-webserver

# Reset DB
docker compose down -v
docker compose up -d
```

### dbt connection failed

```bash
# Test connection
docker compose exec dbt dbt debug
```

Verify `profiles.yml` host = `postgres` (tên service trong docker-compose).

### Marquez UI trống

OpenLineage events cần Airflow trigger DAG. Run:
```bash
make pipeline
```

Sau đó refresh Marquez UI.

### Port conflict

Edit `docker-compose.yml`, đổi port mapping nếu có conflict:
```yaml
ports:
  - "8080:8080"  # đổi 8080 bên trái nếu conflict
```

---

## 📚 Tài liệu học

- [HUONG_DAN_HOC_PROJECT.md](./HUONG_DAN_HOC_PROJECT.md) — Tài liệu fresher (~14k từ)
- [Airflow Docs](https://airflow.apache.org/docs/)
- [dbt Docs](https://docs.getdbt.com/)
- [Great Expectations Docs](https://docs.greatexpectations.io/)
- [OpenLineage Docs](https://openlineage.io/docs/)

---

## 🛣️ Roadmap

### V1 (current)
- [x] Core stack (Airflow + dbt + PostgreSQL)
- [x] Data quality (GE + dbt tests)
- [x] Lineage (OpenLineage + Marquez)
- [x] Monitoring (Prometheus + Grafana)
- [x] Chaos testing

### V2 (planned)
- [ ] Elementary integration (anomaly detection)
- [ ] LLM-powered root cause analysis
- [ ] Data diff in CI/CD (clone Datafold)
- [ ] Cost tracking dashboard

### V3 (vision)
- [ ] Multi-warehouse support (Snowflake, BigQuery)
- [ ] Streaming (Kafka + Flink)
- [ ] Data contracts platform
- [ ] Vietnamese-language Slack alerts + Lark integration

---

## 📝 License

MIT — Tự do dùng, học hỏi, customize.

---

## 🙌 Credits

Built as a learning project for Vietnamese fresher Data Engineers.

Inspired by:
- Monte Carlo, Bigeye, Anomalo (commercial data observability)
- Andreas Kretz, Marc Lamberti, Joe Reis (DE community teachers)

---

**Câu hỏi?** Mở issue trên GitHub hoặc xem [HUONG_DAN_HOC_PROJECT.md](./HUONG_DAN_HOC_PROJECT.md) phần FAQ.
