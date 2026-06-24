# HƯỚNG DẪN GIẢI MÃ TỪNG FILE TRONG PROJECT
## Reference Encyclopedia — File-by-File Walkthrough

> 📖 **Đây là gì?** Doc tra cứu **mỗi file** trong project: nó làm gì, đọc từ đâu, sinh ra đâu, ai dùng nó.
>
> 🎯 **Khi nào dùng?** Khi bạn click vào 1 file và không hiểu nó là gì, mở doc này tra theo path.
>
> 🔗 **Vị trí trong ecosystem**:
> - [HUONG_DAN_HOC_PROJECT.md](HUONG_DAN_HOC_PROJECT.md) — Lý thuyết
> - [HUONG_DAN_CHAY_PROJECT.md](HUONG_DAN_CHAY_PROJECT.md) — Hướng dẫn chạy
> - **HUONG_DAN_FILE_BY_FILE.md** (bạn đang đọc) — Per-file reference
> - [docs/RUNTIME_NOTES.md](docs/RUNTIME_NOTES.md) — Troubleshooting

---

## MỤC LỤC NHANH

- [SECTION 0: TỔNG QUAN & BẢN ĐỒ](#section-0)
- [SECTION 1: INFRASTRUCTURE](#section-1)
  - [docker-compose.yml](#docker-compose)
  - [.env.example](#env-example)
  - [Makefile](#makefile)
  - [.gitignore](#gitignore)
- [SECTION 2: DATABASE INIT](#section-2)
  - [postgres/init/01-create-databases.sh](#01-create-databases)
  - [postgres/init/02-warehouse-schemas.sql](#02-warehouse-schemas)
- [SECTION 3: DATA GENERATORS](#section-3)
  - [data_generator/faker_shopvn.py](#faker-shopvn)
  - [data_generator/daily_increment.py](#daily-increment)
- [SECTION 4: AIRFLOW DAGS](#section-4)
  - [airflow/dags/etl_daily_orders.py](#etl-daily-orders)
  - [airflow/dags/initial_seed.py](#initial-seed)
- [SECTION 5: DBT PROJECT CONFIG](#section-5)
  - [dbt/dbt_project.yml](#dbt-project)
  - [dbt/profiles.yml](#dbt-profiles)
  - [dbt/packages.yml](#dbt-packages)
  - [dbt/models/staging/sources.yml](#dbt-sources)
- [SECTION 6: DBT MODELS](#section-6)
  - [dbt/models/staging/stg_users.sql](#stg-users)
  - [dbt/models/staging/stg_products.sql](#stg-products)
  - [dbt/models/staging/stg_orders.sql](#stg-orders)
  - [dbt/models/staging/schema.yml](#stg-schema)
  - [dbt/models/marts/dim_users.sql](#dim-users)
  - [dbt/models/marts/fct_orders.sql](#fct-orders)
  - [dbt/models/marts/mart_revenue_daily.sql](#mart-revenue)
  - [dbt/models/marts/schema.yml](#marts-schema)
  - [dbt/tests/revenue_within_3_sigma.sql](#revenue-3sigma)
- [SECTION 7: GREAT EXPECTATIONS](#section-7)
  - [great_expectations/great_expectations.yml](#ge-config)
  - [great_expectations/expectations/stg_orders_suite.json](#ge-orders-suite)
  - [great_expectations/expectations/stg_users_suite.json](#ge-users-suite)
  - [great_expectations/checkpoints/daily_checkpoint.yml](#ge-checkpoint)
- [SECTION 8: MONITORING](#section-8)
  - [monitoring/prometheus/prometheus.yml](#prometheus-config)
  - [monitoring/prometheus/rules.yml](#prometheus-rules)
  - [monitoring/alertmanager/alertmanager.yml](#alertmanager)
  - [monitoring/grafana/dashboards/data_health.json](#grafana-dashboard)
  - [monitoring/grafana/provisioning/](#grafana-provisioning)
- [SECTION 9: OPERATIONS](#section-9)
  - [scripts/chaos_monkey.py](#chaos-monkey)
  - [scripts/quick_check.sh](#quick-check)
- [SECTION 10: DOCUMENTATION FILES](#section-10)
- [APPENDIX A: Sơ đồ Data Flow](#appendix-a)
- [APPENDIX B: "Who Produces What" Table](#appendix-b)
- [APPENDIX C: "Who Reads What" Table](#appendix-c)
- [APPENDIX D: Dependency Map](#appendix-d)

---

<a id="section-0"></a>
# SECTION 0: TỔNG QUAN & BẢN ĐỒ

## 0.1 Cấu trúc thư mục project

```
e:/Desktop/project/
│
├── docker-compose.yml         ← FILE QUAN TRỌNG NHẤT (định nghĩa 10 services)
├── Makefile                   ← Shortcuts cho các lệnh hay dùng
├── .env.example               ← Template env vars
├── .gitignore                 ← Git ignore
│
├── postgres/init/             ← Scripts chạy khi PostgreSQL khởi động lần đầu
│   ├── 01-create-databases.sh ← Tạo 3 DBs + 2 users
│   └── 02-warehouse-schemas.sql ← Tạo schemas + bảng raw
│
├── data_generator/            ← Python scripts sinh data giả lập
│   ├── faker_shopvn.py        ← Sinh data ban đầu (1 lần)
│   └── daily_increment.py     ← Sinh data hàng ngày (Airflow gọi)
│
├── airflow/
│   └── dags/
│       ├── etl_daily_orders.py ← PIPELINE CHÍNH (7 tasks)
│       └── initial_seed.py     ← DAG seed thủ công
│
├── dbt/
│   ├── dbt_project.yml        ← Config dbt project
│   ├── profiles.yml           ← Kết nối tới warehouse
│   ├── packages.yml           ← dbt_utils + dbt_expectations
│   ├── models/
│   │   ├── staging/           ← Bronze→Silver
│   │   │   ├── sources.yml    ← Khai báo raw tables
│   │   │   ├── stg_users.sql
│   │   │   ├── stg_products.sql
│   │   │   ├── stg_orders.sql
│   │   │   └── schema.yml     ← Tests cho staging
│   │   └── marts/             ← Silver→Gold
│   │       ├── dim_users.sql
│   │       ├── fct_orders.sql
│   │       ├── mart_revenue_daily.sql
│   │       └── schema.yml
│   └── tests/
│       └── revenue_within_3_sigma.sql ← Singular test (anomaly)
│
├── great_expectations/
│   ├── great_expectations.yml ← Config GE
│   ├── expectations/          ← Suites (JSON)
│   └── checkpoints/           ← Cấu hình chạy
│
├── monitoring/
│   ├── prometheus/
│   │   ├── prometheus.yml     ← Scrape config
│   │   └── rules.yml          ← Alert rules
│   ├── alertmanager/
│   │   └── alertmanager.yml   ← Alert routing
│   └── grafana/
│       ├── dashboards/data_health.json
│       └── provisioning/      ← Auto-load datasource + dashboards
│
├── scripts/
│   ├── chaos_monkey.py        ← 6 chaos scenarios
│   └── quick_check.sh         ← Smoke test
│
└── docs/
    ├── DEMO.md                ← Demo scenarios
    └── RUNTIME_NOTES.md       ← 10 issues + fixes
```

## 0.2 Quy ước ký hiệu trong doc này

| Ký hiệu | Nghĩa |
|---------|-------|
| 📁 | File path |
| 🎯 | Mục đích chính của file |
| 📥 | Input — file/data file này đọc vào |
| 📤 | Output — file/data file này tạo ra |
| 🔗 | Phụ thuộc vào (dependency) |
| 🎯 | Được dùng bởi (consumer) |
| 💻 | Code walkthrough |
| 💡 | Decision — tại sao thiết kế như vậy |
| ⚠️ | Gotcha — bẫy thường gặp |

## 0.3 Sơ đồ Data Flow tổng thể

```
                    ┌────────────────────────────┐
                    │ Python Faker library       │ (external)
                    └──────────────┬─────────────┘
                                   │ uses
                                   ▼
   ┌─────────────────────┐    ┌──────────────────────┐
   │ initial_seed DAG    │───▶│ faker_shopvn.py      │
   │ (1 lần)             │    │ (sinh data lịch sử)  │
   └─────────────────────┘    └──────────┬───────────┘
                                         │ INSERT INTO
                                         ▼
                            ┌─────────────────────────┐
   ┌─────────────────────┐  │  postgres.warehouse     │
   │ etl_daily_orders    │  │  Schema: raw            │
   │ DAG (mỗi đêm)       │──┤  - raw_users            │
   │                     │  │  - raw_products         │
   │ Step 1: generate    │  │  - raw_orders           │
   │ Step 2-5: dbt build │  └────────────┬────────────┘
   │ Step 6: GE check    │               │ dbt run
   │ Step 7: log         │               ▼
   └─────────────────────┘  ┌─────────────────────────┐
            │               │  Schema: marts_staging  │
            │ trigger       │  - stg_users (view)     │
            │ dbt           │  - stg_products (view)  │
            ▼               │  - stg_orders (view)    │
   ┌────────────────────┐   └────────────┬────────────┘
   │ dbt models:        │                │ dbt run
   │ stg_*.sql          │                ▼
   │ dim_users.sql      │   ┌─────────────────────────┐
   │ fct_orders.sql     │   │  Schema: marts_marts    │
   │ mart_revenue_*.sql │   │  - dim_users (table)    │
   └────────────────────┘   │  - fct_orders (table)   │
                            │  - mart_revenue_daily   │
                            └────────────┬────────────┘
                                         │
                            ┌────────────┴────────────┐
                            │                         │
                            ▼                         ▼
                    ┌─────────────────┐     ┌──────────────────┐
                    │ Postgres        │     │ Quality checks   │
                    │ Exporter        │     │ (dbt test + GE)  │
                    └────────┬────────┘     └─────────┬────────┘
                             │                       │
                             ▼                       ▼
                    ┌─────────────────┐    ┌──────────────────┐
                    │ Prometheus      │    │ DAG fail nếu     │
                    │ (mỗi 15s scrape)│    │ vi phạm          │
                    └────────┬────────┘    └─────────┬────────┘
                             │                      │
                             ▼                      ▼
                    ┌─────────────────┐    ┌──────────────────┐
                    │ Grafana         │    │ Alertmanager     │
                    │ dashboards      │    │ → Slack/Webhook  │
                    └─────────────────┘    └──────────────────┘

                    Song song:
                    Airflow tasks ──OpenLineage event──▶ Marquez
```

## 0.4 Cách dùng doc này

**Cách 1 — Đọc tuần tự**: Bắt đầu Section 1, đi xuống. Hiểu cả ecosystem.

**Cách 2 — Tra cứu**: Mở 1 file trong VS Code, không hiểu → Ctrl+F tên file trong doc này.

**Cách 3 — Reverse engineer**: Đọc Appendix B (Who Produces What) để biết bảng X được tạo ở đâu, sửa ở file nào.

---

<a id="section-1"></a>
# SECTION 1: INFRASTRUCTURE

<a id="docker-compose"></a>
### 📁 docker-compose.yml

**🎯 Mục đích**: Định nghĩa và orchestrate **11 services** (containers) tạo nên cả platform. Đây là **file quan trọng nhất** của project — sửa file này = sửa kiến trúc.

**📥 Input**:
- Volumes mount từ host (`./airflow/dags`, `./dbt`, `./postgres/init`, ...)
- Docker images từ Docker Hub
- Environment variables (hardcode hoặc từ `.env`)

**📤 Output**:
- 11 containers chạy: postgres, airflow-init (exit), airflow-web, airflow-scheduler, dbt, marquez, marquez-web, prometheus, grafana, alertmanager, postgres-exporter
- 1 network: `shopvn-network`
- 3 named volumes: `postgres_data`, `prometheus_data`, `grafana_data`

**🔗 Phụ thuộc vào**:
- `./postgres/init/*` (mount vào postgres container)
- `./airflow/dags/*` (mount vào airflow containers)
- `./dbt/*` (mount vào dbt + airflow containers)
- `./monitoring/*` (mount vào prometheus, grafana, alertmanager)
- `./great_expectations/*` (mount vào airflow)

**🎯 Được dùng bởi**:
- Lệnh `docker compose up -d`
- Makefile targets (`make up`, `make down`, ...)
- Tutorials (Phần 2 trong HUONG_DAN_CHAY)

**💻 Code walkthrough**:

**Block 1: YAML anchor `x-airflow-common`** (lines 20-52)
```yaml
x-airflow-common: &airflow-common
  image: apache/airflow:2.8.1-python3.11
  environment:
    AIRFLOW__CORE__EXECUTOR: LocalExecutor
    ...
  volumes:
    - ./airflow/dags:/opt/airflow/dags
    ...
```

→ Đây là **YAML anchor** (`&airflow-common`). 3 service Airflow (`init`, `webserver`, `scheduler`) đều cần CÙNG config. Thay vì copy paste 3 lần, định nghĩa 1 lần rồi `<<: *airflow-common` để reuse.

**Khai báo env vars quan trọng**:
- `AIRFLOW__CORE__EXECUTOR: LocalExecutor` — chạy task trên cùng máy (đơn giản, không cần Celery)
- `AIRFLOW__DATABASE__SQL_ALCHEMY_CONN` — metadata DB của Airflow ở `postgres:5432/airflow`
- `AIRFLOW__CORE__LOAD_EXAMPLES: 'false'` — không load example DAGs (UI sạch)
- `AIRFLOW__CORE__DAGS_ARE_PAUSED_AT_CREATION: 'true'` — DAG mặc định paused (an toàn)
- `AIRFLOW__OPENLINEAGE__TRANSPORT` — gửi lineage events tới Marquez API
- `AIRFLOW_CONN_WAREHOUSE` — auto-tạo Airflow Connection tên `warehouse` (DAG dùng `PostgresHook(conn_id='warehouse')`)
- `_PIP_ADDITIONAL_REQUIREMENTS` — cài thêm 7 packages mỗi lần container start (xem ⚠️ bên dưới)

**Block 2: Service `postgres`** (lines 58-74)
```yaml
postgres:
  image: postgres:15
  environment:
    POSTGRES_USER: postgres
    POSTGRES_PASSWORD: postgres
    POSTGRES_MULTIPLE_DATABASES: airflow,warehouse,marquez
  volumes:
    - postgres_data:/var/lib/postgresql/data       # data persistent
    - ./postgres/init:/docker-entrypoint-initdb.d  # init scripts
  healthcheck:
    test: ["CMD", "pg_isready", "-U", "postgres"]
```

- `image: postgres:15` — official PostgreSQL 15
- `POSTGRES_MULTIPLE_DATABASES` — env biến TỰ CHẾ (PostgreSQL official không có), `01-create-databases.sh` đọc biến này để tạo 3 DBs
- `volumes`: 2 mount
  - `postgres_data:/var/lib/...` — named volume giữ data sau restart
  - `./postgres/init` — scripts trong này chạy KHI VOLUME MỚI tạo lần đầu (xem ⚠️)
- `healthcheck` — Docker kiểm tra postgres ready không mỗi 10s; các services khác `depends_on: condition: service_healthy` sẽ đợi

**Block 3: Service `airflow-init`** (lines 79-94)
```yaml
airflow-init:
  <<: *airflow-common
  entrypoint: /bin/bash
  command:
    - -c
    - |
      airflow db migrate
      airflow users create --username admin --password admin ...
  restart: "no"
```

- Chạy `airflow db migrate` để tạo schema Airflow trong DB `airflow`
- Tạo user `admin/admin`
- `restart: "no"` — chạy 1 lần rồi exit. KHÔNG restart.
- `service_completed_successfully` ở `webserver`/`scheduler` đợi init exit code 0.

**Block 4: Services `airflow-webserver` + `airflow-scheduler`** (lines 96-118)
```yaml
airflow-webserver:
  <<: *airflow-common
  command: webserver
  ports:
    - "8082:8080"      # ⚠️ Đã đổi từ 8080 → 8082 vì port 8080 conflict
```

- Inherit từ `airflow-common`, override `command` thành `webserver` hoặc `scheduler`
- Port mapping `host:container`, đổi sang 8082 để tránh xung đột

**Block 5: Service `dbt`** (lines 123-136)
```yaml
dbt:
  image: ghcr.io/dbt-labs/dbt-postgres:1.7.4
  volumes:
    - ./dbt:/usr/app/dbt
  working_dir: /usr/app/dbt
  environment:
    DBT_PROFILES_DIR: /usr/app/dbt
  entrypoint: ["tail", "-f", "/dev/null"]
```

- Image official của dbt Labs
- `entrypoint: tail -f /dev/null` = **container chạy chờ vô hạn**, không làm gì cả
- Tutorial gọi `docker exec shopvn-dbt dbt run` để dùng container này
- Tuy nhiên, Airflow DAG hiện đang cài `dbt-postgres` trực tiếp vào Airflow image (xem `_PIP_ADDITIONAL_REQUIREMENTS`) → DAG không cần dbt container

**Block 6: Services Marquez** (lines 141-168)
```yaml
marquez:                           # backend (lineage server)
  image: marquezproject/marquez:0.45.0
  ports: ["5000:5000", "5001:5001"]
  environment:
    MARQUEZ_DB_HOST: postgres
    MARQUEZ_DB_USER: postgres
    MARQUEZ_DB_PASSWORD: postgres
    MARQUEZ_DB_NAME: marquez

marquez-web:                       # frontend (UI React)
  image: marquezproject/marquez-web:0.45.0
  ports: ["3000:3000"]
  environment:
    MARQUEZ_HOST: marquez          # gọi backend container theo tên service
```

- Port 5000 = API REST, 5001 = admin endpoint
- Marquez UI ở port 3000 — đây là Express app gọi API marquez:5000

**Block 7: Monitoring stack** (lines 173-219)

Prometheus:
- Mount `prometheus.yml` + `rules.yml` (read-only configs)
- `prometheus_data` volume giữ time-series data

Grafana:
- Port `3030:3000` (sửa vì 3000 đã dùng cho marquez-web)
- Mount `provisioning/` để auto-load datasource + dashboards lần đầu start
- `grafana_data` giữ user settings, custom dashboards

Alertmanager:
- Mount `alertmanager.yml` (routing rules)

**Block 8: Postgres-exporter** (lines 224-234)
```yaml
postgres-exporter:
  image: prometheuscommunity/postgres-exporter:v0.15.0
  environment:
    DATA_SOURCE_NAME: "postgresql://postgres:postgres@postgres:5432/warehouse?sslmode=disable"
```

- Sidecar container đọc PostgreSQL stats và expose ở `/metrics` (port 9187)
- Prometheus scrape endpoint này mỗi 15s → metric vào time-series DB

**Block 9: Volumes & Networks** (lines 236-243)
```yaml
volumes:
  postgres_data:
  prometheus_data:
  grafana_data:

networks:
  default:
    name: shopvn-network
```

- 3 named volumes — Docker quản lý ở host, persistent qua restart
- Network mặc định tên `shopvn-network` — tất cả containers nói chuyện được qua tên service (`postgres`, `marquez`, ...)

**💡 Decisions**:
- **Dùng `_PIP_ADDITIONAL_REQUIREMENTS`** thay vì build custom Airflow image — đơn giản setup, chấp nhận chậm (~5 phút mỗi restart). Production nên build image.
- **Port 8082 cho Airflow** — đổi vì 8080 hay conflict với apps khác trên Windows
- **PostgreSQL chia 3 DBs** trong 1 container — đơn giản (đỡ tốn RAM 3 containers riêng)
- **YAML anchor** — DRY principle cho config Airflow

**⚠️ Gotchas**:
- **Init scripts chỉ chạy 1 lần** (khi volume MỚI). Nếu sửa `02-warehouse-schemas.sql` thì phải `docker compose down -v` để xóa volume rồi `up -d` lại.
- **`_PIP_ADDITIONAL_REQUIREMENTS` chạy mỗi restart** — Airflow Web ready mất 5-10 phút lần đầu.
- **Marquez dùng password mặc định** `marquez/marquez` (development config). Postgres init script tạo user `marquez` để khớp.
- **Grafana port 3030 không phải 3000** — đừng thử `http://localhost:3000` (cái đó là Marquez UI).

---

<a id="env-example"></a>
### 📁 .env.example

**🎯 Mục đích**: Template các environment variables. User copy thành `.env` thật và điền giá trị.

**📥 Input**: Không có (file static)

**📤 Output**: Không sinh gì (chỉ là template)

**🔗 Phụ thuộc vào**: Không có

**🎯 Được dùng bởi**: User → tạo `.env` từ template này. Docker Compose tự đọc `.env` khi `docker compose up`.

**💻 Nội dung chính**:
```bash
# PostgreSQL
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres
POSTGRES_DB=warehouse

# Airflow
AIRFLOW_UID=50000
AIRFLOW_ADMIN_USER=admin
AIRFLOW_ADMIN_PASSWORD=admin

# Slack webhook (optional, cho alerting)
SLACK_WEBHOOK_URL=

# OpenLineage
OPENLINEAGE_URL=http://marquez:5000
OPENLINEAGE_NAMESPACE=shopvn-airflow
```

**💡 Decisions**:
- `.env.example` được commit (an toàn), `.env` được `.gitignore` (chứa secrets thật)
- Hardcode `admin/admin` cho dev — production phải đổi

**⚠️ Gotchas**:
- Hiện tại docker-compose.yml **hardcode** các giá trị, không thực sự đọc `.env`. File này thiên về **documentation** hơn là actively dùng.
- Khi extend project (vd thêm Slack alerts), cần update docker-compose để `${SLACK_WEBHOOK_URL}` thì lúc đó `.env` mới active.

---

<a id="makefile"></a>
### 📁 Makefile

**🎯 Mục đích**: Shortcuts cho ~30 lệnh hay dùng. Thay vì gõ lệnh dài `docker compose exec shopvn-dbt dbt run --profiles-dir...`, chỉ cần `make dbt-run`.

**📥 Input**: User gõ `make <target>` trong terminal

**📤 Output**: Chạy lệnh tương ứng (gọi docker compose / docker exec)

**🔗 Phụ thuộc vào**: `docker-compose.yml`, `docker` CLI

**🎯 Được dùng bởi**: User trên terminal

**💻 Code walkthrough**:

**Block 1: `.PHONY` declaration** (line ~16)
```makefile
.PHONY: help up down restart logs ps clean seed pipeline ...
```
→ Khai báo targets là **phony** (không phải file). Đảm bảo `make up` chạy lệnh kể cả có file tên `up` trong thư mục.

**Block 2: `help` target** (lines 18-50)
```makefile
help:
	@echo "ShopVN Data Observability Project"
	@echo "Setup:"
	@echo "  make up           Start all services"
	...
```
→ Gõ `make` hoặc `make help` → in ra danh sách lệnh. Format tự bằng `@echo`.

**Block 3: Lifecycle targets** (lines 55-72)
```makefile
up:
	docker compose up -d

down:
	docker compose down

clean:
	@read confirm && [ "$$confirm" = "yes" ] && docker compose down -v || echo "Aborted."
```
- `up`/`down` = wrappers đơn giản
- `clean` = `down -v` (xóa volume) với confirmation prompt → an toàn

**Block 4: Operations targets** (lines 79-91)
```makefile
seed:
	docker compose exec airflow-scheduler python /opt/airflow/data_generator/faker_shopvn.py \
		--users 1000 --products 200 --orders-per-day 500 --days 30 --host postgres

pipeline:
	docker compose exec airflow-scheduler airflow dags trigger etl_daily_orders
```
→ Gọi qua `docker compose exec` thay vì `docker exec` — đảm bảo dùng đúng project context

**Block 5: dbt targets** (lines 99-119)
```makefile
dbt-deps:
	docker compose exec dbt dbt deps

dbt-run:
	docker compose exec dbt dbt run

dbt-docs:
	docker compose exec dbt dbt docs generate
	docker compose exec -d dbt dbt docs serve --port 8000 --no-browser
```
→ `-d` ở `dbt docs serve` = detached (chạy nền)

**Block 6: Chaos testing targets** (lines 137-156)
```makefile
chaos-drop:
	python scripts/chaos_monkey.py --scenario drop_rows --severity 0.05 --confirm

chaos-null:
	python scripts/chaos_monkey.py --scenario inject_nulls --column amount --severity 0.10 --confirm
```
→ `--confirm` skip prompt (vì Makefile non-interactive)

**Block 7: Info targets** (lines 163-185)
```makefile
urls:
	@echo "  Airflow         http://localhost:8082   (admin/admin)"
	...
```

**💡 Decisions**:
- Dùng `@echo` (có `@` đầu) → không in lệnh ra, chỉ in output
- Tab indent (không space) — Makefile bắt buộc
- Single `&&` chain — fail-fast

**⚠️ Gotchas**:
- **Windows không có `make` mặc định** — cần Git Bash hoặc cài qua Chocolatey
- `make clean` có prompt confirm với `read` — không hoạt động nếu non-tty (CI/CD)
- Một số target dùng `docker compose exec` thay vì `docker exec` — cần chạy trong thư mục có docker-compose.yml

---

<a id="gitignore"></a>
### 📁 .gitignore

**🎯 Mục đích**: Bảo Git **bỏ qua** các file không nên commit (secrets, generated files, OS files).

**📥 Input**: Patterns dạng glob

**📤 Output**: Git không tracking các files match patterns

**💻 Nội dung quan trọng**:
```
# Secrets
.env
.env.local

# Python
__pycache__/
*.pyc

# Airflow generated
airflow/logs/

# dbt generated
dbt/target/
dbt/dbt_packages/
dbt/logs/

# Great Expectations
great_expectations/uncommitted/

# Docker
postgres_data/
prometheus_data/
grafana_data/

# IDE
.vscode/
.idea/
```

**💡 Decisions**:
- Ignore `dbt/target/` — generated mỗi lần `dbt run`
- Ignore `airflow/logs/` — sinh ra rất nhanh, ko commit
- KHÔNG ignore `dbt/.user.yml` — dbt CLI tự tạo, nhỏ, OK commit (hoặc add nếu muốn)

**⚠️ Gotchas**: Nếu lỡ commit file vào git rồi mới thêm vào `.gitignore`, file vẫn được track. Cần `git rm --cached <file>`.

---

<a id="section-2"></a>
# SECTION 2: DATABASE INITIALIZATION

<a id="01-create-databases"></a>
### 📁 postgres/init/01-create-databases.sh

**🎯 Mục đích**: Khi PostgreSQL container start LẦN ĐẦU, script này tạo 3 databases (`airflow`, `warehouse`, `marquez`) + 2 users (`airflow`, `marquez`).

**📥 Input**:
- Env var `POSTGRES_MULTIPLE_DATABASES` từ docker-compose.yml (giá trị: `airflow,warehouse,marquez`)
- Env var `POSTGRES_USER=postgres` (superuser)

**📤 Output**:
- 3 databases mới trong PostgreSQL
- User `airflow` với password `airflow` (cho Airflow metadata)
- User `marquez` với password `marquez` (cho Marquez lineage)
- Grants quyền tương ứng

**🔗 Phụ thuộc vào**: PostgreSQL official image (`postgres:15`) — image này tự động chạy mọi `.sh` và `.sql` trong `/docker-entrypoint-initdb.d/` lần đầu.

**🎯 Được dùng bởi**:
- PostgreSQL container khởi tạo
- Sau đó: Airflow connect tới DB `airflow` user `airflow`; Marquez tới DB `marquez` user `marquez`

**💻 Code walkthrough**:

```bash
#!/bin/bash
set -e -u   # exit on error, treat unset vars as error

function create_database() {
    local database=$1
    psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" <<-EOSQL
        CREATE DATABASE $database;
        GRANT ALL PRIVILEGES ON DATABASE $database TO $POSTGRES_USER;
EOSQL
}

# Loop qua "airflow,warehouse,marquez", tạo từng DB
for db in $(echo $POSTGRES_MULTIPLE_DATABASES | tr ',' ' '); do
    create_database $db
done

# Tạo user airflow
psql --username "$POSTGRES_USER" <<-EOSQL
    CREATE USER airflow WITH PASSWORD 'airflow';
    GRANT ALL PRIVILEGES ON DATABASE airflow TO airflow;
EOSQL

# Tương tự cho marquez
psql --username "$POSTGRES_USER" <<-EOSQL
    CREATE USER marquez WITH PASSWORD 'marquez';
    GRANT ALL PRIVILEGES ON DATABASE marquez TO marquez;
EOSQL

# Cấp quyền schema public cho marquez (Marquez chạy migration cần)
psql --username "$POSTGRES_USER" --dbname marquez <<-EOSQL
    GRANT ALL ON SCHEMA public TO marquez;
    ALTER SCHEMA public OWNER TO marquez;
EOSQL
```

**💡 Decisions**:
- **HEREDOC pattern** (`<<-EOSQL ... EOSQL`) → multi-line SQL trong bash, dễ đọc
- **`ON_ERROR_STOP=1`** → psql exit nếu lỗi (không tiếp tục)
- **`POSTGRES_MULTIPLE_DATABASES`** không phải feature official, mà là **pattern** community → script đọc env này tự handle

**⚠️ Gotchas**:
- **Init script chỉ chạy KHI volume mới**. Nếu sửa script này rồi `docker compose restart postgres` → KHÔNG re-run. Phải `docker compose down -v` (xóa volume).
- File phải có permission executable (`chmod +x`). Trên Windows có thể cần `git update-index --chmod=+x`.
- Encoding LF, không CRLF — Bash trên Linux không hiểu CRLF.

---

<a id="02-warehouse-schemas"></a>
### 📁 postgres/init/02-warehouse-schemas.sql

**🎯 Mục đích**: Trong database `warehouse`, tạo **4 schemas** + **5 bảng cơ sở** + **3 indexes**. Đây là "khung xương" của data warehouse.

**📥 Input**: Không có — chạy SQL pure

**📤 Output**:
- 4 schemas: `raw`, `staging`, `marts`, `metadata`
- 3 bảng raw: `raw.raw_users`, `raw.raw_products`, `raw.raw_orders`
- 2 bảng metadata: `metadata.pipeline_runs`, `metadata.quality_check_results`
- 3 indexes trên `raw.raw_orders`

**🔗 Phụ thuộc vào**: Database `warehouse` (do `01-create-databases.sh` tạo)

**🎯 Được dùng bởi**:
- `data_generator/faker_shopvn.py` INSERT vào `raw.*` tables
- `dbt/models/staging/sources.yml` khai báo `raw.*` tables là sources
- `dbt run` tạo schemas `marts_staging`, `marts_marts` (xem ⚠️)
- Airflow log vào `metadata.pipeline_runs`

**💻 Code walkthrough**:

**Block 1: Switch database + tạo schemas**
```sql
\c warehouse;
CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS staging;
CREATE SCHEMA IF NOT EXISTS marts;
CREATE SCHEMA IF NOT EXISTS metadata;
```

- `\c warehouse` = psql meta-command "connect to warehouse" (do init script đang ở DB `postgres`)
- `IF NOT EXISTS` = idempotent (chạy lại không lỗi)

**Block 2: `raw.raw_users`**
```sql
CREATE TABLE IF NOT EXISTS raw.raw_users (
    user_id      INTEGER PRIMARY KEY,
    email        VARCHAR(255),
    full_name    VARCHAR(255),
    phone        VARCHAR(20),
    country      VARCHAR(50),
    tier         VARCHAR(20),       -- bronze, silver, gold, platinum
    created_at   TIMESTAMP,
    ingested_at  TIMESTAMP DEFAULT NOW()
);
```

- `user_id` là PK — chống duplicate
- `email`, `full_name` nullable — Faker có thể sinh NULL (rare)
- `tier` ENUM-like — không dùng PostgreSQL ENUM type (mất linh hoạt khi thêm giá trị mới)
- `ingested_at` DEFAULT NOW() — auto-timestamp khi insert (dùng cho freshness check)

**Block 3: `raw.raw_products`** — schema tương tự users

**Block 4: `raw.raw_orders`** (bảng quan trọng nhất)
```sql
CREATE TABLE IF NOT EXISTS raw.raw_orders (
    order_id      INTEGER PRIMARY KEY,
    user_id       INTEGER,            -- FK logic (không enforce)
    product_id    INTEGER,            -- FK logic
    quantity      INTEGER,
    amount        NUMERIC(12, 2),     -- ⚠️ Cột này bị chaos test inject NULL
    status        VARCHAR(20),
    payment_method VARCHAR(30),
    created_at    TIMESTAMP,
    ingested_at   TIMESTAMP DEFAULT NOW()
);
```

- `user_id`/`product_id` KHÔNG enforce FOREIGN KEY → cho phép insert trước/sau bảng cha (mô phỏng async ingestion thực tế)
- `amount NUMERIC(12,2)` = số decimal 12 digits, 2 sau dấu phẩy (tối đa 9,999,999,999.99 VND)

**Block 5: Metadata tables**
```sql
CREATE TABLE IF NOT EXISTS metadata.pipeline_runs (
    run_id        SERIAL PRIMARY KEY,
    pipeline_name VARCHAR(100),
    status        VARCHAR(20),
    started_at    TIMESTAMP,
    ended_at      TIMESTAMP,
    rows_processed INTEGER,
    error_message TEXT
);

CREATE TABLE IF NOT EXISTS metadata.quality_check_results (...);
```

- `SERIAL` = auto-increment integer (PostgreSQL idiom)
- `pipeline_runs` ghi log mỗi lần DAG chạy (do task `log_success` trong DAG INSERT vào)
- `quality_check_results` — chưa dùng trong code hiện tại nhưng có sẵn cho mở rộng

**Block 6: Indexes**
```sql
CREATE INDEX IF NOT EXISTS idx_orders_user_id ON raw.raw_orders(user_id);
CREATE INDEX IF NOT EXISTS idx_orders_created_at ON raw.raw_orders(created_at);
CREATE INDEX IF NOT EXISTS idx_orders_status ON raw.raw_orders(status);
```

- 3 columns hay query nhất → tăng tốc dbt models
- `idx_orders_created_at` quan trọng nhất — daily query group by date

**Block 7: Grants**
```sql
GRANT ALL ON ALL TABLES IN SCHEMA raw TO postgres;
...
```

- Cấp quyền cho `postgres` (superuser) trên tất cả bảng vừa tạo
- Cần thiết vì dbt connect user `postgres` để CREATE table trong `marts_staging`, `marts_marts`

**💡 Decisions**:
- **Không dùng FK constraints** trên raw — flexible với data lỗi (real-world raw data thường dirty)
- **Schemas `staging` và `marts`** được CREATE NHƯNG dbt sẽ tạo **schema khác** (`marts_staging`, `marts_marts`) vì cấu hình `+schema: staging` trong dbt_project.yml → final schema = `<default schema "marts">_<+schema "staging">` = `marts_staging`. **Hai schema `staging`/`marts` trong file này gần như UNUSED**.
- **`ingested_at` DEFAULT NOW()** — pattern phổ biến để track "khi nào row được nhập"

**⚠️ Gotchas**:
- `schemas/staging`/`marts` trống — confused fresher tưởng dbt build vào đây. Thực tế dbt build vào `marts_staging`/`marts_marts`.
- Nếu cần re-run script này, phải `down -v` (xóa volume) — `IF NOT EXISTS` ngăn lỗi nhưng không update bảng đã có.
- Khi thêm cột mới (vd: `referral_code`), CHỈ thêm vào file này KHÔNG đủ — phải reset volume hoặc viết migration thủ công.

---

<a id="section-3"></a>
# SECTION 3: DATA GENERATORS

<a id="faker-shopvn"></a>
### 📁 data_generator/faker_shopvn.py

**🎯 Mục đích**: Sinh dữ liệu giả lập (synthetic) cho ShopVN — **chạy 1 lần ban đầu** để seed lịch sử 30 ngày. Dùng Python `Faker` library với locale Việt Nam (`vi_VN`).

**📥 Input**:
- CLI args: `--users`, `--products`, `--orders-per-day`, `--days`, `--host`, `--port`
- PostgreSQL connection (host, port từ args)

**📤 Output**: INSERT rows vào 3 bảng:
- `raw.raw_users` (mặc định 1000)
- `raw.raw_products` (mặc định 200)
- `raw.raw_orders` (mặc định 500 × 30 = 15000)

**🔗 Phụ thuộc vào**:
- Python packages: `faker`, `psycopg2`, `argparse`
- PostgreSQL container running
- Bảng raw đã tạo (`02-warehouse-schemas.sql` đã chạy)

**🎯 Được dùng bởi**:
- User chạy thủ công: `python faker_shopvn.py`
- DAG `initial_seed.py` gọi qua subprocess
- `make seed` target

**💻 Code walkthrough**:

**Block 1: Imports + Faker setup** (lines 13-26)
```python
import argparse, random
from datetime import datetime, timedelta
from decimal import Decimal
import psycopg2
from faker import Faker
from psycopg2.extras import execute_batch

fake = Faker('vi_VN')   # Locale Việt Nam → tên Nguyễn/Trần/Lê, địa chỉ VN
Faker.seed(42)           # Seed cố định → output reproducible
random.seed(42)
```

- `Faker('vi_VN')` → `fake.name()` trả "Nguyễn Văn A", `fake.address()` trả địa chỉ VN
- `seed(42)` → mỗi lần chạy ra cùng kết quả (tốt cho test)
- `Decimal` thay `float` → tránh lỗi precision tài chính

**Block 2: Constants** (lines 28-45)
```python
TIERS = ['bronze', 'silver', 'gold', 'platinum']
TIER_WEIGHTS = [0.5, 0.3, 0.15, 0.05]   # 50% bronze, 30% silver, ...

CATEGORIES = ['electronics', 'fashion', 'home', ...]
PAYMENT_METHODS = ['cod', 'momo', 'zalopay', 'credit_card', 'bank_transfer']
ORDER_STATUSES = ['pending', 'paid', 'shipped', 'delivered', 'cancelled']
STATUS_WEIGHTS = [0.05, 0.15, 0.20, 0.55, 0.05]   # mô phỏng phân phối thực tế

COUNTRIES = ['VN', 'TH', 'SG', 'MY', 'ID', 'PH']
COUNTRY_WEIGHTS = [0.85, 0.04, 0.04, 0.03, 0.02, 0.02]  # 85% VN
```

- **Weighted choices** — `random.choices(TIERS, weights=TIER_WEIGHTS)` sinh phân phối thực tế (đa số khách bronze)
- Payment methods include `momo`, `zalopay` → VN-specific
- Status weights: 55% delivered = "đa số đơn hoàn tất"

**Block 3: `get_connection`** (line 51)
```python
def get_connection(host='localhost', port=5432):
    return psycopg2.connect(
        host=host, port=port,
        user='postgres', password='postgres',
        database='warehouse'
    )
```

- Hardcode credentials — OK cho dev/demo
- Khi script chạy trong Airflow container, dùng `--host postgres` (tên service Docker)

**Block 4: `generate_users(n)`** (lines 64-78)
```python
def generate_users(n: int) -> list:
    users = []
    for user_id in range(1, n + 1):
        users.append((
            user_id,
            fake.email(),
            fake.name(),
            fake.phone_number()[:20],            # cắt độ dài
            random.choices(COUNTRIES, weights=COUNTRY_WEIGHTS)[0],
            random.choices(TIERS, weights=TIER_WEIGHTS)[0],
            fake.date_time_between(start_date='-2y', end_date='-1d'),  # ngày đăng ký 2 năm qua
        ))
    return users
```

- `user_id` từ 1 → n (sequential, không random)
- `fake.email()`, `fake.name()` từ Faker
- `fake.date_time_between(start_date='-2y', end_date='-1d')` → ngày random 2 năm qua
- Return list of tuples — sẵn sàng cho `execute_batch`

**Block 5: `generate_products(n)`** (tương tự generate_users)

**Block 6: `generate_orders`** (lines 95-125)
```python
def generate_orders(n_users, n_products, orders_per_day, days):
    orders = []
    order_id = 1
    end_date = datetime.now()

    for day_offset in range(days, 0, -1):
        day_date = end_date - timedelta(days=day_offset)

        for _ in range(orders_per_day):
            user_id = random.randint(1, n_users)
            product_id = random.randint(1, n_products)
            quantity = random.randint(1, 5)
            amount = Decimal(quantity * random.randint(10000, 1000000))
            status = random.choices(ORDER_STATUSES, weights=STATUS_WEIGHTS)[0]
            payment = random.choice(PAYMENT_METHODS)
            created_at = day_date + timedelta(
                hours=random.randint(0, 23),
                minutes=random.randint(0, 59)
            )
            orders.append((order_id, user_id, product_id, quantity, amount, status, payment, created_at))
            order_id += 1
    return orders
```

- **Nested loop**: outer = `days`, inner = `orders_per_day`
- `random.randint(1, n_users)` — chọn user random (có thể trùng → 1 user nhiều đơn)
- `quantity * random.randint(10000, 1000000)` — amount = số tròn (10k-1M VND per unit)
- `created_at` random trong ngày — không gom 1 giờ

**Block 7: Insert helpers** (lines 134-165)
```python
def insert_users(conn, users):
    sql = """
        INSERT INTO raw.raw_users
            (user_id, email, full_name, phone, country, tier, created_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (user_id) DO NOTHING
    """
    with conn.cursor() as cur:
        execute_batch(cur, sql, users, page_size=500)
    conn.commit()
```

- **`execute_batch`** (psycopg2 helper) — batch insert 500 rows/round → nhanh hơn execute từng row
- **`ON CONFLICT (user_id) DO NOTHING`** — idempotent (chạy lại không duplicate)

**Block 8: `main()`** (lines 173-205)
```python
parser = argparse.ArgumentParser(...)
parser.add_argument('--users', type=int, default=1000)
...
args = parser.parse_args()

print(f"[*] Connecting to PostgreSQL at {args.host}:{args.port}...")
conn = get_connection(host=args.host, port=args.port)

print(f"[*] Generating {args.users} users...")
users = generate_users(args.users)
insert_users(conn, users)
...
```

- CLI standard: argparse + descriptive output
- Flow: connect → generate → insert (cho mỗi entity type)

**💡 Decisions**:
- **Faker locale `vi_VN`** — tên + địa chỉ Vietnamese (CV portfolio bonus)
- **Weighted distribution** thay vì uniform — data thực tế không uniform
- **Idempotent** với `ON CONFLICT DO NOTHING` — chạy lại an toàn
- **Decimal cho amount** — không float (tránh `0.1 + 0.2 != 0.3`)
- **Seed `42`** — reproducible (debug dễ)

**⚠️ Gotchas**:
- **Hardcode credentials** — OK cho dev, KHÔNG cho production (dùng env vars hoặc Vault)
- **`fake.phone_number()[:20]`** — Faker phone có thể > 20 chars, cắt cứng → vài số bị mất phần đuôi
- **Vietnamese tên có thể nhìn "lạ"** — Faker combine ngẫu nhiên template, không phải tên thật
- **`order_id` bắt đầu từ 1** — Nếu chạy script 2 lần với args khác nhau, có thể conflict ID. (Thực tế OK vì `DO NOTHING`).

---

<a id="daily-increment"></a>
### 📁 data_generator/daily_increment.py

**🎯 Mục đích**: Giống `faker_shopvn.py` nhưng chỉ sinh **đơn hàng cho 1 ngày cụ thể**. Được DAG `etl_daily_orders` gọi mỗi đêm để mô phỏng "data mới đến".

**📥 Input**:
- CLI args: `--date YYYY-MM-DD` (default: yesterday), `--count` (default 500), `--host`
- PostgreSQL hiện có users + products (từ initial seed)

**📤 Output**: INSERT ~500 rows vào `raw.raw_orders` cho ngày được chỉ định

**🔗 Phụ thuộc vào**:
- `raw.raw_users`, `raw.raw_products` phải có data (script query `MAX(user_id)`, `MAX(product_id)`)
- Cùng deps Python như faker_shopvn

**🎯 Được dùng bởi**:
- DAG task `generate_data` (`etl_daily_orders.py`) — gọi qua `subprocess.run`

**💻 Code walkthrough**:

**Block 1: `get_max_ids(conn)`** — query 3 max IDs để biết user/product range + start order_id
```python
def get_max_ids(conn):
    with conn.cursor() as cur:
        cur.execute("SELECT COALESCE(MAX(user_id), 0) FROM raw.raw_users")
        max_user = cur.fetchone()[0]
        ...
    return max_user, max_product, max_order
```
- `COALESCE(..., 0)` — xử lý case bảng trống (return 0 thay vì NULL)
- `max_order` dùng làm `start_order_id = max_order + 1` → không trùng

**Block 2: `generate_daily_orders`** (giống faker_shopvn nhưng chỉ cho 1 ngày)
```python
def generate_daily_orders(target_date, count, max_user, max_product, start_order_id):
    orders = []
    for i in range(count):
        order_id = start_order_id + i
        user_id = random.randint(1, max_user) if max_user > 0 else 1
        ...
        created_at = target_date.replace(
            hour=random.randint(0, 23),
            minute=random.randint(0, 59),
            second=random.randint(0, 59),
        )
        orders.append((order_id, user_id, product_id, quantity, amount, status, payment, created_at))
    return orders
```

**Block 3: Insert** (giống faker_shopvn `insert_orders`, dùng `ON CONFLICT DO NOTHING`)

**💡 Decisions**:
- **Idempotency**: `--date` cho phép re-run cùng ngày, `ON CONFLICT DO NOTHING` đảm bảo không duplicate
- **Default date = yesterday** — pipeline chạy 2h sáng nên data hôm qua
- **Separate file thay vì script chính** — clean separation of concerns

**⚠️ Gotchas**:
- Nếu chưa seed (`faker_shopvn.py` chưa chạy), `max_user=0` → script báo lỗi `No users/products`
- `--date` parse format `YYYY-MM-DD` cứng — không support timezone

---

<a id="section-4"></a>
# SECTION 4: AIRFLOW DAGs

<a id="etl-daily-orders"></a>
### 📁 airflow/dags/etl_daily_orders.py

**🎯 Mục đích**: **DAG chính của project** — pipeline 7 tasks chạy mỗi đêm 2h sáng. Đây là file user sửa nhiều nhất khi customize.

**📥 Input**:
- `data_generator/daily_increment.py` (qua subprocess)
- `dbt/models/*` (qua `dbt run`)
- PostgreSQL connection `warehouse` (đã setup qua env `AIRFLOW_CONN_WAREHOUSE`)

**📤 Output**:
- Rows mới trong `raw.raw_orders` (qua task 1)
- Models trong `marts_staging.*` + `marts_marts.*` (qua tasks 2-5)
- Row trong `metadata.pipeline_runs` (qua task 7)
- OpenLineage events → Marquez (auto, qua provider plugin)

**🔗 Phụ thuộc vào**:
- `data_generator/daily_increment.py`
- `dbt/dbt_project.yml`, `dbt/profiles.yml`, `dbt/models/*`
- Airflow Connection `warehouse` (auto-tạo từ env `AIRFLOW_CONN_WAREHOUSE`)
- Python packages: `dbt-postgres`, `apache-airflow-providers-postgres`

**🎯 Được dùng bởi**:
- Airflow scheduler — trigger theo cron `0 2 * * *`
- User trigger manual qua UI hoặc API
- `make pipeline` target

**💻 Code walkthrough**:

**Block 1: Default args** (lines 32-39)
```python
default_args = {
    'owner': 'data-team',
    'depends_on_past': False,    # task này không cần task trước (run cũ) thành công
    'email_on_failure': False,
    'retries': 1,                # retry 1 lần nếu fail
    'retry_delay': timedelta(minutes=5),
}
```

- `depends_on_past=False` — task fail hôm nay không block tasks ngày mai
- `retries=1` — tổng cộng 2 lần thử (1 original + 1 retry)
- `retry_delay=5min` — đợi 5 phút giữa retries

**Block 2: Helper `generate_daily_data`** (lines 46-62)
```python
def generate_daily_data(**context):
    import subprocess
    execution_date = context['logical_date'].strftime('%Y-%m-%d')
    result = subprocess.run(
        ['python', '/opt/airflow/data_generator/daily_increment.py',
         '--date', execution_date, '--count', '500', '--host', 'postgres'],
        capture_output=True, text=True
    )
    print("STDOUT:", result.stdout)
    if result.returncode != 0:
        raise RuntimeError(f"Data generation failed: {result.stderr}")
```

- `**context` — Airflow inject context vào kwargs (dag, run_id, logical_date, ...)
- `context['logical_date']` — ngày data được xử lý (không phải clock time)
- `subprocess.run` chạy Python script bên ngoài DAG file
- `capture_output=True` → stdout/stderr không in trực tiếp, lưu vào `result`
- `raise RuntimeError` → Airflow mark task FAILED

**Block 3: Helper `log_pipeline_run`** (lines 65-80)
```python
def log_pipeline_run(status: str, **context):
    hook = PostgresHook(postgres_conn_id='warehouse')
    hook.run(
        """INSERT INTO metadata.pipeline_runs
           (pipeline_name, status, started_at, ended_at)
           VALUES (%s, %s, %s, %s)""",
        parameters=(
            context['dag'].dag_id,
            status,
            context['data_interval_start'],
            datetime.now(),
        ),
    )
```

- `PostgresHook(postgres_conn_id='warehouse')` — đọc connection từ Airflow metastore. Connection `warehouse` được auto-tạo từ env `AIRFLOW_CONN_WAREHOUSE` trong docker-compose.
- `hook.run(sql, parameters=...)` → parameterized query (chống SQL injection)
- Log mỗi DAG run vào metadata table

**Block 4: Helper `run_great_expectations`** (lines 83-134)
```python
def run_great_expectations(**context):
    hook = PostgresHook(postgres_conn_id='warehouse')
    checks = [
        ("RAW: amount NULL rate < 1%", "SELECT (COUNT(*) FILTER (WHERE amount IS NULL))::float / NULLIF(COUNT(*),0) < 0.01 FROM raw.raw_orders"),
        ("RAW: status in valid set", "SELECT bool_and(status IN ('pending','paid',...)) FROM raw.raw_orders"),
        ("RAW: row count growing (vs yesterday)", "SELECT COUNT(*) >= 100 FROM raw.raw_orders WHERE created_at >= CURRENT_DATE - INTERVAL '2 days'"),
        ("STG: order_id unique", "SELECT COUNT(*) = COUNT(DISTINCT order_id) FROM marts_staging.stg_orders"),
        ("STG: row count > 1000", "SELECT COUNT(*) >= 1000 FROM marts_staging.stg_orders"),
        ("STG: status in valid set", "..."),
        ("MARTS: revenue positive", "SELECT bool_and(revenue > 0) FROM marts_marts.mart_revenue_daily"),
    ]

    failures = []
    for name, sql in checks:
        result = hook.get_first(sql)
        passed = bool(result[0]) if result else False
        if not passed:
            failures.append(name)

    if failures:
        raise RuntimeError(f"Quality checks FAILED: {failures}")
```

- **Đây là CORE LOGIC của GE check** — kiểm tra 7 expectations xuyên 3 layer
- Mỗi check trả về boolean (TRUE = pass)
- `hook.get_first(sql)` → fetch 1 row đầu
- `failures = []` collect tên check fail, raise nếu có
- Mỗi check tách rời, thay đổi không ảnh hưởng nhau

**Block 5: DAG definition** (lines 141-150)
```python
with DAG(
    dag_id='etl_daily_orders',
    default_args=default_args,
    schedule='0 2 * * *',       # cron: 2h sáng mỗi ngày
    start_date=datetime(2026, 6, 1),
    catchup=False,              # không backfill khi enable DAG
    max_active_runs=1,          # cùng lúc chỉ 1 run (tránh race condition)
    tags=['shopvn', 'etl', 'daily'],
) as dag:
```

- `catchup=False` — nếu enable DAG hôm nay với `start_date=2026-06-01`, KHÔNG chạy backfill 14 runs cũ
- `max_active_runs=1` — quan trọng cho ETL (1 run dùng warehouse, run khác đợi)

**Block 6: Tasks** (lines 152-211)
```python
generate_data = PythonOperator(
    task_id='generate_data',
    python_callable=generate_daily_data,
)

dbt_env = {
    'DBT_PROFILES_DIR': '/opt/airflow/dbt',
    'DBT_LOG_PATH': '/tmp/dbt_logs',
    'DBT_TARGET_PATH': '/tmp/dbt_target',
}

dbt_run_staging = BashOperator(
    task_id='dbt_run_staging',
    bash_command='cd /opt/airflow/dbt && dbt run --select staging',
    env=dbt_env,
    append_env=True,
)
```

- `PythonOperator` → call Python function
- `BashOperator` → run shell command
- `env=dbt_env, append_env=True` — env vars truyền cho bash. `append_env=True` = giữ env hiện có + thêm dbt_env (KHÔNG override)
- `--select staging` → chỉ build models trong folder `staging/`

**`DBT_LOG_PATH=/tmp/dbt_logs`** = workaround permission Windows volume mount (xem RUNTIME_NOTES #4)

**Block 7: Dependencies** (lines 216-224)
```python
(
    generate_data
    >> dbt_run_staging
    >> dbt_test_staging
    >> dbt_run_marts
    >> dbt_test_marts
    >> ge_validate
    >> log_success
)
```

- `>>` = "then" — task bên trái xong rồi task bên phải chạy
- Linear flow (không có branching)
- `log_success` có `trigger_rule='all_success'` → chỉ chạy nếu TẤT CẢ upstream success

**💡 Decisions**:
- **Inline GE check thay vì `great_expectations checkpoint run`** — GE 0.18 setup phức tạp cho demo. Inline đơn giản nhưng ít linh hoạt (xem RUNTIME_NOTES #6).
- **Check RAW layer trong ge_validate** — vì stg_orders đã filter NULL ra, không check raw thì chaos không bắt được (xem incident demo).
- **Subprocess gọi script Python ngoài** — separation of concerns: DAG = orchestration, script = logic.
- **`PostgresHook` qua connection_id** thay vì hardcode credentials — best practice.

**⚠️ Gotchas**:
- **Khi sửa `_PIP_ADDITIONAL_REQUIREMENTS`** trong docker-compose, scheduler & web phải restart → Airflow phải reinstall 5-10 phút.
- **`max_active_runs=1`** + manual trigger nhiều lần → bị queue. Khi muốn unblock: mark old runs failed qua API.
- **Inline GE check** không có Data Docs HTML — debugging khó hơn full GE setup.
- **OpenLineage chỉ track jobs**, không track datasets vì `BashOperator` không có default extractor (xem RUNTIME_NOTES #9).

---

<a id="initial-seed"></a>
### 📁 airflow/dags/initial_seed.py

**🎯 Mục đích**: DAG manual-trigger để seed dữ liệu lịch sử ban đầu (1 lần). Sau khi chạy xong có thể disable.

**📥 Input**: User trigger thủ công

**📤 Output**: Gọi `faker_shopvn.py` qua subprocess → INSERT 1000 users, 200 products, 15000 orders

**🔗 Phụ thuộc vào**: `data_generator/faker_shopvn.py`

**🎯 Được dùng bởi**: User trong Airflow UI → DAGs → `initial_seed` → Trigger

**💻 Code highlights**:
```python
def seed_historical_data(**context):
    import subprocess
    result = subprocess.run(
        ['python', '/opt/airflow/data_generator/faker_shopvn.py',
         '--users', '1000', '--products', '200',
         '--orders-per-day', '500', '--days', '30',
         '--host', 'postgres'],
        capture_output=True, text=True
    )
    if result.returncode != 0:
        raise RuntimeError(f"Seed failed: {result.stderr}")

with DAG(
    dag_id='initial_seed',
    schedule=None,            # ← KHÁC etl_daily: manual trigger only
    start_date=datetime(2026, 1, 1),
    catchup=False,
    tags=['shopvn', 'setup', 'one-time'],
) as dag:
    seed = PythonOperator(
        task_id='seed_historical_data',
        python_callable=seed_historical_data,
    )
```

**💡 Decisions**:
- `schedule=None` → chỉ chạy khi user trigger thủ công
- `tags=['one-time']` → đánh dấu "chạy 1 lần"
- Cũng có thể dùng `make seed` để skip DAG (chạy script trực tiếp qua `docker exec`)

**⚠️ Gotchas**:
- Chạy 2 lần KHÔNG tạo duplicate (vì `ON CONFLICT DO NOTHING`), nhưng cũng KHÔNG thêm data mới (vì `user_id` cố định 1-1000)
- Để re-seed thực sự: `docker compose down -v` trước rồi `up -d` rồi trigger seed

---

<a id="section-5"></a>
# SECTION 5: DBT PROJECT CONFIG

<a id="dbt-project"></a>
### 📁 dbt/dbt_project.yml

**🎯 Mục đích**: Config gốc của dbt project — xác định tên project, paths, materialization defaults.

**📥 Input**: dbt CLI đọc file này khi chạy bất kỳ command nào

**📤 Output**: Không sinh data; chỉ là metadata

**💻 Nội dung chính**:
```yaml
name: 'shopvn_analytics'
version: '1.0.0'
config-version: 2

profile: 'shopvn'              # tham chiếu profile trong profiles.yml

model-paths: ["models"]
analysis-paths: ["analyses"]
test-paths: ["tests"]
seed-paths: ["seeds"]
macro-paths: ["macros"]

clean-targets:
  - "target"
  - "dbt_packages"

models:
  shopvn_analytics:
    staging:
      +materialized: view      # staging = view (nhẹ, refresh nhanh)
      +schema: staging         # final schema = <profile-schema>_staging
    marts:
      +materialized: table     # marts = table (dùng nhiều, query nhanh)
      +schema: marts
```

**💡 Decisions**:
- `profile: shopvn` → đọc config kết nối từ `profiles.yml` profile name "shopvn"
- `+materialized: view` cho staging → mỗi `dbt run` recompute từ raw (data luôn fresh, nhưng query chậm hơn table)
- `+materialized: table` cho marts → INSERT thực vào physical table, query nhanh nhưng cần dbt run lại để update
- `+schema: staging` → dbt prefix schema → cuối cùng schema = `marts_staging` (do default schema trong profile là `marts`)

**⚠️ Gotchas**:
- **Schema naming**: `marts` (profile default) + `_staging` (suffix) = `marts_staging`. Tên này dễ confuse — không liên quan tới folder `marts/`.
- Khi đổi `+schema`, dbt tạo schema MỚI nhưng KHÔNG drop schema cũ. Phải dọn thủ công.

---

<a id="dbt-profiles"></a>
### 📁 dbt/profiles.yml

**🎯 Mục đích**: Connection settings tới warehouse. dbt đọc file này để biết connect đâu, user nào, schema mặc định nào.

**📥 Input**: Đường dẫn `DBT_PROFILES_DIR` env var (mặc định `~/.dbt/`)

**📤 Output**: dbt khởi tạo connection object

**💻 Nội dung chính**:
```yaml
shopvn:
  target: dev
  outputs:
    dev:
      type: postgres
      host: postgres
      port: 5432
      user: postgres
      password: postgres
      dbname: warehouse
      schema: marts          # ← default schema
      threads: 4
      keepalives_idle: 0
```

- `shopvn` = profile name (khớp `profile: shopvn` trong dbt_project.yml)
- `target: dev` = mặc định target. Có thể có thêm `prod`, `staging`.
- `schema: marts` → cuối cùng dbt tạo bảng ở `marts.<table>`. Nhưng `+schema: staging` trong dbt_project.yml override thành `marts_staging.<table>`.
- `threads: 4` → 4 models build song song

**💡 Decisions**:
- Đặt `profiles.yml` cùng project (thay vì `~/.dbt/`) → easier portability
- Hardcode credentials — OK cho dev. Production dùng env vars: `password: "{{ env_var('DBT_PASSWORD') }}"`.

**⚠️ Gotchas**:
- `host: postgres` chỉ work trong Docker network (alias service). Trên host phải dùng `localhost`.
- `DBT_PROFILES_DIR` env phải set đúng. Trong Airflow DAG đã set `/opt/airflow/dbt` (mount của host project).

---

<a id="dbt-packages"></a>
### 📁 dbt/packages.yml + package-lock.yml

**🎯 Mục đích**: Khai báo dbt packages (như `requirements.txt` của Python). Lock file giữ version cố định.

**📥 Input**: `dbt deps` command

**📤 Output**: Folder `dbt/dbt_packages/` với code của packages

**💻 packages.yml**:
```yaml
packages:
  - package: dbt-labs/dbt_utils
    version: 1.1.1
  - package: calogica/dbt_expectations
    version: 0.10.3
```

- **`dbt_utils`** — 30+ macros tiện ích: `generate_surrogate_key`, `expression_is_true`, `pivot`, ...
- **`dbt_expectations`** — port của Great Expectations cho dbt. 60+ tests như `expect_column_values_to_be_between`, etc.

**💻 package-lock.yml** (auto-generated bởi `dbt deps`):
```yaml
packages:
  - package: dbt-labs/dbt_utils
    version: 1.1.1
  - package: calogica/dbt_expectations
    version: 0.10.3
  - package: calogica/dbt_date    # transitive dependency
    version: 0.10.1
sha1_hash: ...
```

- Đảm bảo reproducible builds (team khác `dbt deps` ra cùng version)

**💡 Decisions**:
- Pin version cụ thể (`1.1.1`) thay vì `>=1.0.0` — tránh breaking change bất ngờ
- Lock file → commit để teammates ra cùng version

**⚠️ Gotchas**:
- Khi update `packages.yml`, phải chạy `dbt deps` lại
- `dbt_expectations` có `metaplane/dbt_expectations` mới hơn (calogica deprecated) — xem warning của `dbt deps`

---

<a id="dbt-sources"></a>
### 📁 dbt/models/staging/sources.yml

**🎯 Mục đích**: Khai báo các bảng **raw** (không do dbt tạo) là "sources" — để dbt biết và có thể test/track freshness.

**📥 Input**: Tables `raw.raw_users`, `raw.raw_products`, `raw.raw_orders`

**📤 Output**: dbt source object — referenced trong models qua `{{ source('raw', 'raw_orders') }}`

**💻 Nội dung quan trọng**:
```yaml
version: 2

sources:
  - name: raw                   # logical name
    schema: raw                 # schema thực tế trong PG
    database: warehouse
    description: "Bảng thô từ source systems (mô phỏng)"

    freshness:
      warn_after:  {count: 25, period: hour}
      error_after: {count: 48, period: hour}
    loaded_at_field: ingested_at

    tables:
      - name: raw_orders
        columns:
          - name: order_id
            tests:
              - unique
              - not_null
          - name: user_id
            tests:
              - not_null
              - relationships:
                  to: source('raw', 'raw_users')
                  field: user_id
          - name: status
            tests:
              - accepted_values:
                  values: ['pending', 'paid', 'shipped', 'delivered', 'cancelled']
```

**Cách dùng trong models**: `SELECT * FROM {{ source('raw', 'raw_orders') }}` → dbt compile thành `SELECT * FROM warehouse.raw.raw_orders`

**💡 Decisions**:
- **`loaded_at_field: ingested_at`** + freshness → `dbt source freshness` check column này so với NOW()
- **`relationships` test ở source level** → bắt orphan rows ở raw, không đợi staging
- Source vs model — sources là "input", models là "dbt build"

**⚠️ Gotchas**:
- `dbt run` KHÔNG chạy tests on source. Phải `dbt test --select source:raw` riêng.
- `dbt source freshness` chỉ check, không build gì — KHÔNG nằm trong `dbt build`.

---

<a id="section-6"></a>
# SECTION 6: DBT MODELS

<a id="stg-users"></a>
### 📁 dbt/models/staging/stg_users.sql

**🎯 Mục đích**: Clean & standardize bảng `raw_users` → tạo VIEW `marts_staging.stg_users`. Cleaning rules: email lowercase, validate format, trim spaces.

**📥 Input**: `{{ source('raw', 'raw_users') }}` → `warehouse.raw.raw_users`

**📤 Output**: VIEW `warehouse.marts_staging.stg_users`

**🔗 Được dùng bởi**:
- `dim_users.sql` (qua `{{ ref('stg_users') }}`)
- `fct_orders.sql` (JOIN users)
- dbt tests trong `staging/schema.yml`

**💻 Code**:
```sql
{{ config(materialized='view') }}

WITH source AS (
    SELECT * FROM {{ source('raw', 'raw_users') }}
),

cleaned AS (
    SELECT
        user_id,
        LOWER(TRIM(email))      AS email,
        TRIM(full_name)         AS full_name,
        phone,
        UPPER(country)          AS country,
        LOWER(tier)             AS tier,
        created_at,
        ingested_at
    FROM source
    WHERE email IS NOT NULL
      AND email LIKE '%@%'
)

SELECT * FROM cleaned
```

**Walkthrough**:
- `{{ config(materialized='view') }}` → override default (vẫn là view, redundant nhưng explicit)
- `WITH source AS (...), cleaned AS (...)` → CTE pattern (sạch hơn nested subqueries)
- `LOWER(TRIM(email))` → bình thường hóa email
- `UPPER(country)` → ISO country codes uppercase (VN, TH)
- `LOWER(tier)` → bronze/silver/gold/platinum lowercase
- `WHERE email LIKE '%@%'` → filter sơ bộ email không hợp lệ

**💡 Decisions**:
- CTE pattern `source → cleaned` → standard dbt pattern
- WHERE ở staging — clean ngay từ silver layer

**⚠️ Gotchas**: View → mỗi query phải re-execute logic. Với 1000 rows OK; production large data nên dùng `incremental`.

---

<a id="stg-products"></a>
### 📁 dbt/models/staging/stg_products.sql

**🎯 Mục đích**: Tương tự stg_users — clean bảng products.

**💻 Code chính**:
```sql
{{ config(materialized='view') }}

SELECT
    product_id,
    TRIM(name)           AS product_name,
    LOWER(category)      AS category,
    price,
    stock,
    created_at,
    ingested_at
FROM {{ source('raw', 'raw_products') }}
WHERE price > 0
```

**Decisions**: Rename `name` → `product_name` (tránh xung đột với reserved keyword)

---

<a id="stg-orders"></a>
### 📁 dbt/models/staging/stg_orders.sql

**🎯 Mục đích**: Clean orders + thêm `order_date` column. **Đây là model có hành vi quan trọng cho chaos demo**.

**💻 Code**:
```sql
{{ config(materialized='view') }}

SELECT
    order_id,
    user_id,
    product_id,
    quantity,
    amount,
    LOWER(status)              AS status,
    payment_method,
    created_at,
    DATE(created_at)           AS order_date,
    ingested_at
FROM {{ source('raw', 'raw_orders') }}
WHERE amount > 0           -- ⚠️ DÒNG QUAN TRỌNG NHẤT
  AND user_id IS NOT NULL
  AND product_id IS NOT NULL
```

**💡 Decisions**:
- `DATE(created_at)` → tách date riêng (dễ aggregate)
- `LOWER(status)` → defensive (nếu source case khác)

**⚠️ Gotchas — LIÊN HỆ INCIDENT CHAOS**:
- **`WHERE amount > 0`** → filter NULL ra. Khi chaos inject NULL vào raw, `stg_orders` MẤT 5000 rows nhưng vẫn pass dbt tests.
- → **Đây là lý do cần check RAW layer trong `ge_validate`** (xem `etl_daily_orders.py` checks).
- Nếu xóa `WHERE amount > 0` → dbt test `not_null` trên amount sẽ fail (catch được chaos). Nhưng sẽ làm dirty marts.

---

<a id="stg-schema"></a>
### 📁 dbt/models/staging/schema.yml

**🎯 Mục đích**: Define dbt tests cho 3 staging models.

**💻 Highlights**:
```yaml
version: 2

models:
  - name: stg_orders
    columns:
      - name: order_id
        tests:
          - unique
          - not_null
      - name: user_id
        tests:
          - not_null
          - relationships:
              to: ref('stg_users')
              field: user_id
      - name: status
        tests:
          - accepted_values:
              values: ['pending','paid','shipped','delivered','cancelled']
      - name: amount
        tests:
          - not_null
```

**4 loại test builtin**:
- `unique` — column unique
- `not_null` — không null
- `accepted_values` — chỉ chứa giá trị trong set
- `relationships` — FK valid

**⚠️ Gotchas**: Test trên stg_orders.amount KHÔNG bắt được chaos NULL vì stg_orders đã filter NULL ra rồi (luôn pass).

---

<a id="dim-users"></a>
### 📁 dbt/models/marts/dim_users.sql

**🎯 Mục đích**: User dimension table — thông tin user + lifetime stats (LTV, total orders, lifecycle stage).

**📥 Input**: `stg_users`, `stg_orders`

**📤 Output**: TABLE `marts_marts.dim_users` (~1000 rows)

**💻 Code walkthrough**:
```sql
{{ config(materialized='table') }}

WITH users AS (
    SELECT * FROM {{ ref('stg_users') }}
),

user_stats AS (
    SELECT
        user_id,
        COUNT(*)                                          AS total_orders,
        SUM(amount)                                       AS lifetime_value,
        SUM(amount) FILTER (WHERE status IN ('delivered', 'shipped')) AS completed_value,
        MAX(created_at)                                   AS last_order_at,
        MIN(created_at)                                   AS first_order_at
    FROM {{ ref('stg_orders') }}
    GROUP BY user_id
)

SELECT
    u.user_id,
    u.email,
    u.full_name,
    u.phone,
    u.country,
    u.tier,
    u.created_at                                AS registered_at,
    COALESCE(s.total_orders, 0)                AS total_orders,
    COALESCE(s.lifetime_value, 0)              AS lifetime_value,
    COALESCE(s.completed_value, 0)             AS completed_value,
    s.first_order_at,
    s.last_order_at,
    CASE
        WHEN s.last_order_at IS NULL THEN 'never_purchased'
        WHEN s.last_order_at >= NOW() - INTERVAL '30 days' THEN 'active'
        WHEN s.last_order_at >= NOW() - INTERVAL '90 days' THEN 'at_risk'
        ELSE 'churned'
    END                                         AS lifecycle_stage
FROM users u
LEFT JOIN user_stats s ON u.user_id = s.user_id
```

**Highlights**:
- **2 CTEs**: `users` (dimension data), `user_stats` (aggregated facts từ orders)
- **`FILTER (WHERE ...)`** — PostgreSQL conditional aggregation
- **`LEFT JOIN`** users + user_stats → giữ user kể cả họ chưa có đơn (lifetime_value = 0)
- **`COALESCE(s.total_orders, 0)`** → NULL → 0 cho users chưa mua
- **`CASE WHEN ... THEN 'active'/'at_risk'/'churned'`** → segment users (rule-based)

**💡 Decisions**:
- **Materialized=table** (override default) — dim_users query rất nhiều (dashboard), table nhanh hơn view
- **lifecycle_stage** logic theo "last order within X days" — standard customer lifecycle pattern
- **`registered_at` alias** từ `created_at` → semantic rõ hơn

**⚠️ Gotchas**:
- `dim_users` chạy SAU `stg_users` + `stg_orders`. Dbt tự resolve dependency từ `ref()`.
- Nếu `stg_orders` mất rows (như chaos), `dim_users` sẽ tính LTV sai cho user đó (silently).

---

<a id="fct-orders"></a>
### 📁 dbt/models/marts/fct_orders.sql

**🎯 Mục đích**: Fact table chính — mỗi row = 1 order với enrichment (user country/tier, product category, business flags).

**📥 Input**: `stg_orders`, `stg_users`, `stg_products`

**📤 Output**: TABLE `marts_marts.fct_orders` (~15000+ rows)

**💻 Code**:
```sql
{{ config(materialized='table') }}

WITH orders AS (
    SELECT * FROM {{ ref('stg_orders') }}
),
users AS (
    SELECT user_id, country, tier FROM {{ ref('stg_users') }}
),
products AS (
    SELECT product_id, category, price AS unit_price FROM {{ ref('stg_products') }}
)

SELECT
    o.order_id,
    o.user_id,
    o.product_id,
    o.order_date,
    o.created_at,
    o.quantity,
    o.amount,
    o.status,
    o.payment_method,
    u.country,
    u.tier                                   AS user_tier,
    p.category                               AS product_category,
    p.unit_price,
    -- Business flags
    CASE WHEN o.status IN ('delivered', 'shipped', 'paid') THEN TRUE ELSE FALSE END AS is_successful,
    CASE WHEN o.status = 'cancelled' THEN TRUE ELSE FALSE END                       AS is_cancelled
FROM orders o
LEFT JOIN users u    ON o.user_id = u.user_id
LEFT JOIN products p ON o.product_id = p.product_id
```

**Walkthrough**:
- **3 CTEs** — separate concerns, easier debug
- **Select chỉ cột cần** từ users/products → giảm overhead
- **`LEFT JOIN`** → giữ order ngay cả khi user/product bị xóa (defensive)
- **Business flags** `is_successful`, `is_cancelled` → dashboard query đơn giản hơn `WHERE status IN (...)`

**💡 Decisions**:
- **Fact table denormalized** — JOIN sẵn user info + product info để dashboard không phải join nữa
- **Boolean flags** → dễ aggregate (`SUM(is_successful)` thay vì count case)
- **Alias `p.price AS unit_price`** → tránh confuse với `o.amount`

**⚠️ Gotchas**:
- Nếu user/product bị xóa trong source, LEFT JOIN → country/tier/category NULL → dashboard nhận NULL.
- Test `unique(order_id)` → đảm bảo không duplicate khi JOIN.

---

<a id="mart-revenue"></a>
### 📁 dbt/models/marts/mart_revenue_daily.sql

**🎯 Mục đích**: Aggregated table cho dashboard — doanh thu theo ngày × country × tier × category.

**📥 Input**: `fct_orders`

**📤 Output**: TABLE `marts_marts.mart_revenue_daily` (~2500 rows)

**💻 Code**:
```sql
{{ config(materialized='table') }}

WITH orders AS (
    SELECT * FROM {{ ref('fct_orders') }}
    WHERE is_successful = TRUE
)

SELECT
    order_date,
    country,
    user_tier,
    product_category,
    COUNT(DISTINCT order_id)             AS total_orders,
    COUNT(DISTINCT user_id)              AS unique_customers,
    SUM(quantity)                        AS units_sold,
    SUM(amount)                          AS revenue,
    AVG(amount)                          AS avg_order_value,
    MAX(amount)                          AS max_order_value
FROM orders
GROUP BY 1, 2, 3, 4
ORDER BY order_date DESC, revenue DESC
```

**Walkthrough**:
- **`WHERE is_successful = TRUE`** → chỉ tính doanh thu từ đơn thành công
- **`COUNT(DISTINCT order_id)`** redundant vì order_id unique, nhưng explicit cho rõ ràng
- **`COUNT(DISTINCT user_id)`** → số khách duy nhất (1 user có thể 5 đơn → đếm 1)
- **`GROUP BY 1, 2, 3, 4`** → group theo 4 cột đầu (PostgreSQL shorthand)

**💡 Decisions**:
- Pre-aggregate → dashboard load tức thì (không phải scan toàn fact table)
- Group by 4 dimensions → linh hoạt drill-down

**⚠️ Gotchas**: `is_successful` từ `fct_orders` — nếu logic của `is_successful` đổi, mart_revenue cần `dbt run` lại.

---

<a id="marts-schema"></a>
### 📁 dbt/models/marts/schema.yml

**🎯 Mục đích**: Tests cho 3 marts models.

**💻 Highlights**:
```yaml
models:
  - name: dim_users
    columns:
      - name: user_id
        tests: [unique, not_null]
      - name: lifecycle_stage
        tests:
          - accepted_values:
              values: ['never_purchased', 'active', 'at_risk', 'churned']
      - name: lifetime_value
        tests:
          - not_null
          - dbt_utils.expression_is_true:
              expression: ">= 0"      # ← custom test từ dbt_utils
```

**Note**: `dbt_utils.expression_is_true` là test từ package dbt_utils (xem packages.yml).

---

<a id="revenue-3sigma"></a>
### 📁 dbt/tests/revenue_within_3_sigma.sql

**🎯 Mục đích**: **Singular test** (không phải generic test) — detect anomaly doanh thu hôm qua.

**📥 Input**: `mart_revenue_daily`

**📤 Output**: 0 rows = PASS; rows trả về = WARN (severity=warn)

**💻 Code**:
```sql
{{ config(severity='warn') }}

WITH daily_revenue AS (
    SELECT order_date, SUM(revenue) AS day_revenue
    FROM {{ ref('mart_revenue_daily') }}
    GROUP BY order_date
),

stats AS (
    SELECT AVG(day_revenue) AS mean_rev, STDDEV(day_revenue) AS std_rev
    FROM daily_revenue
    WHERE order_date < CURRENT_DATE - INTERVAL '1 day'
),

today AS (
    SELECT day_revenue FROM daily_revenue WHERE order_date = CURRENT_DATE - INTERVAL '1 day'
)

SELECT
    t.day_revenue,
    s.mean_rev,
    s.std_rev,
    ABS(t.day_revenue - s.mean_rev) / NULLIF(s.std_rev, 0) AS z_score
FROM today t
CROSS JOIN stats s
WHERE s.std_rev > 0
  AND ABS(t.day_revenue - s.mean_rev) / s.std_rev > 3
```

**Walkthrough**:
- **`{{ config(severity='warn') }}`** → fail = warning, không block downstream
- **`daily_revenue`** CTE: aggregate theo ngày
- **`stats`** CTE: tính mean + stddev cho baseline (loại trừ ngày hôm qua)
- **`today`** CTE: lấy hôm qua
- **WHERE z-score > 3** → trả rows nếu vi phạm (chuẩn 3-sigma rule)

**💡 Decisions**:
- **Singular test** (single SQL file in `tests/`) → cho 1 use case cụ thể không tái sử dụng
- **`severity=warn`** vì test này có false positive (hôm qua chạy generate_data có thể tăng doanh thu bất thường — đã từng fire trong demo)
- **`NULLIF(s.std_rev, 0)`** → tránh divide by zero

**⚠️ Gotchas**:
- Trong demo trước, test này fired vì DAG `generate_data` thêm 500 đơn → hôm qua tăng đột biến. Đó là **false positive** trong context.
- Nếu muốn detect REAL anomaly: cần exclude data sinh từ pipeline (chỉ count organic data).

---

<a id="section-7"></a>
# SECTION 7: GREAT EXPECTATIONS

<a id="ge-config"></a>
### 📁 great_expectations/great_expectations.yml

**🎯 Mục đích**: Config gốc của GE — datasources, stores (nơi lưu suites/results), Data Docs site.

**📥 Input**: GE CLI/library đọc file này khi khởi tạo `DataContext`

**📤 Output**: GE DataContext object (programmatic)

**💻 Highlights**:
```yaml
config_version: 3.0

datasources:
  warehouse_postgres:
    class_name: Datasource
    execution_engine:
      class_name: SqlAlchemyExecutionEngine
      connection_string: postgresql://postgres:postgres@postgres:5432/warehouse
    data_connectors:
      default_inferred_data_connector:
        class_name: InferredAssetSqlDataConnector
        include_schema_name: true

stores:
  expectations_store:
    class_name: ExpectationsStore
    store_backend:
      class_name: TupleFilesystemStoreBackend
      base_directory: expectations/
  validations_store:
    ...
  checkpoint_store:
    base_directory: checkpoints/

data_docs_sites:
  local_site:
    class_name: SiteBuilder
    store_backend:
      base_directory: uncommitted/data_docs/local_site/
```

**Walkthrough**:
- **`datasource warehouse_postgres`** → định nghĩa connection
- **`SqlAlchemyExecutionEngine`** → GE dùng SQLAlchemy để query DB
- **`InferredAssetSqlDataConnector`** → tự discover tables, mỗi table = 1 "asset"
- **Stores**: expectations (suites JSON), validations (results), checkpoints
- **Data Docs**: HTML report tự sinh trong `uncommitted/data_docs/`

**💡 Decisions**:
- Filesystem store (đơn giản) thay vì cloud
- `uncommitted/` được `.gitignore` (chứa run results lớn)

**⚠️ Gotchas**:
- **Hiện tại GE KHÔNG chạy** trong DAG (DAG dùng inline pandas check thay vì `great_expectations checkpoint run`). Config này là "ready-to-use" nếu sau này migrate sang full GE.
- GE 0.18 syntax — version 0.19+ đã đổi nhiều.

---

<a id="ge-orders-suite"></a>
### 📁 great_expectations/expectations/stg_orders_suite.json

**🎯 Mục đích**: Suite các expectations cho bảng `stg_orders` — 13 checks.

**📥 Input**: GE Checkpoint chỉ định suite này

**📤 Output**: Validation result (JSON)

**💻 Cấu trúc**:
```json
{
  "expectation_suite_name": "stg_orders_suite",
  "expectations": [
    {
      "expectation_type": "expect_table_row_count_to_be_between",
      "kwargs": {"min_value": 1000, "max_value": 1000000}
    },
    {
      "expectation_type": "expect_column_to_exist",
      "kwargs": {"column": "order_id"}
    },
    {
      "expectation_type": "expect_column_values_to_be_unique",
      "kwargs": {"column": "order_id"}
    },
    {
      "expectation_type": "expect_column_values_to_be_between",
      "kwargs": {
        "column": "amount",
        "min_value": 1, "max_value": 1000000000,
        "mostly": 0.99
      }
    },
    {
      "expectation_type": "expect_column_values_to_be_in_set",
      "kwargs": {
        "column": "status",
        "value_set": ["pending", "paid", "shipped", "delivered", "cancelled"]
      },
      "meta": {
        "notes": "Bắt SEMANTIC DRIFT — nếu backend thêm status mới chưa update"
      }
    }
  ]
}
```

**Lý giải mỗi expectation**:
- `expect_table_row_count_to_be_between` — bảng phải có ít nhất 1000 rows
- `expect_column_to_exist` — schema check
- `expect_column_values_to_be_unique` — order_id unique
- `expect_column_values_to_be_between` với `mostly: 0.99` → 99% rows trong range OK (1% tolerance)
- `expect_column_values_to_be_in_set` cho status → catch semantic drift
- `meta.notes` → documentation cho dev/PM hiểu vì sao có check này

**💡 Decisions**:
- JSON format (không phải YAML) — GE 0.18 standard
- `mostly` parameter → tolerance soft fail
- Suite tách riêng theo bảng → dễ maintain

**⚠️ Gotchas**: Suite KHÔNG được dùng trong DAG hiện tại (xem GE config gotchas).

---

<a id="ge-users-suite"></a>
### 📁 great_expectations/expectations/stg_users_suite.json

Tương tự stg_orders_suite, nhưng cho users. Highlights:
```json
{
  "expectation_type": "expect_column_values_to_match_regex",
  "kwargs": {
    "column": "email",
    "regex": "^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\\.[a-zA-Z]{2,}$",
    "mostly": 0.95
  }
}
```

→ Regex check email — `mostly: 0.95` (5% tolerance).

---

<a id="ge-checkpoint"></a>
### 📁 great_expectations/checkpoints/daily_checkpoint.yml

**🎯 Mục đích**: Cấu hình "chạy 2 suites trên 2 tables" — checkpoint chính của project.

**💻 Highlights**:
```yaml
name: daily_checkpoint
class_name: Checkpoint
run_name_template: "%Y%m%d-%H%M%S-daily-checkpoint"

validations:
  - batch_request:
      datasource_name: warehouse_postgres
      data_connector_name: default_inferred_data_connector
      data_asset_name: staging.stg_orders
      data_connector_query: {index: -1}
    expectation_suite_name: stg_orders_suite

  - batch_request:
      ...
      data_asset_name: staging.stg_users
    expectation_suite_name: stg_users_suite

action_list:
  - name: store_validation_result
    action: {class_name: StoreValidationResultAction}
  - name: update_data_docs
    action: {class_name: UpdateDataDocsAction}
```

- 2 validations chạy: stg_orders với suite stg_orders_suite, stg_users với suite stg_users_suite
- `action_list` → sau khi validate: lưu result + update Data Docs HTML

**💡 Decisions**: `index: -1` → lấy batch mới nhất (PostgreSQL = toàn bảng hiện tại)

**⚠️ Gotchas**: Run bằng `great_expectations checkpoint run daily_checkpoint` — phải có DataContext init (`great_expectations init`).

---

<a id="section-8"></a>
# SECTION 8: MONITORING

<a id="prometheus-config"></a>
### 📁 monitoring/prometheus/prometheus.yml

**🎯 Mục đích**: Config Prometheus — scrape interval, alertmanager wiring, scrape targets.

**📥 Input**: Mount qua docker-compose

**📤 Output**: Prometheus tự action (scrape metrics, evaluate rules)

**💻 Code**:
```yaml
global:
  scrape_interval: 15s          # đi lấy metrics mỗi 15s
  evaluation_interval: 15s      # check alert rules mỗi 15s
  external_labels:
    cluster: shopvn-local
    env: dev

rule_files:
  - "rules.yml"                 # đọc thêm rules.yml

alerting:
  alertmanagers:
    - static_configs:
        - targets:
            - alertmanager:9093  # gửi alert đến alertmanager container

scrape_configs:
  - job_name: 'prometheus'      # self-monitor
    static_configs:
      - targets: ['localhost:9090']

  - job_name: 'postgres'
    static_configs:
      - targets: ['postgres-exporter:9187']
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'pg_.*'
        action: keep            # chỉ giữ metrics bắt đầu pg_
```

**💡 Decisions**:
- `15s scrape` — tradeoff giữa độ chi tiết và tải hệ thống
- `keep pg_.*` → filter chỉ PostgreSQL metrics (giảm cardinality)
- External labels → tag mọi metric với env/cluster (multi-env setup)

**⚠️ Gotchas**:
- `alertmanager:9093` chỉ work trong Docker network
- Thêm scrape job mới phải restart Prometheus (`docker compose restart prometheus`)

---

<a id="prometheus-rules"></a>
### 📁 monitoring/prometheus/rules.yml

**🎯 Mục đích**: Define alert rules — điều kiện để Prometheus fire alert.

**📥 Input**: Metrics đang scrape

**📤 Output**: Alert events → Alertmanager

**💻 Code walkthrough**:

**Group 1: Infrastructure**
```yaml
- alert: PostgresDown
  expr: pg_up == 0
  for: 1m
  labels: {severity: critical, team: data-platform}
  annotations:
    summary: "PostgreSQL is down"
    description: "..."
    runbook_url: "https://docs.shopvn.local/runbooks/postgres-down"

- alert: PostgresHighConnections
  expr: pg_stat_database_numbackends > 80
  for: 5m
  labels: {severity: warning, team: data-platform}
```

- **`expr`** = PromQL — điều kiện. `pg_up == 0` → postgres-exporter không scrape được.
- **`for: 1m`** → phải fire liên tục 1 phút mới alert (tránh noise).
- **`labels`** — dùng để route alert (Alertmanager match theo labels).
- **`annotations`** — human-readable. `{{ $value }}` → giá trị metric tại thời điểm fire.

**Group 2: Data quality**
```yaml
- alert: TableRowCountAnomaly
  expr: |
    (
      pg_stat_user_tables_n_live_tup{schemaname="marts"}
      - pg_stat_user_tables_n_live_tup{schemaname="marts"} offset 1d
    ) / pg_stat_user_tables_n_live_tup{schemaname="marts"} offset 1d
    < -0.5
  for: 5m
```

- **`offset 1d`** → so sánh với 1 ngày trước (PromQL feature)
- Logic: `(now - yesterday) / yesterday < -0.5` → mất > 50% rows
- Fire nếu vi phạm liên tục 5 phút

```yaml
- alert: TableNotUpdated
  expr: time() - pg_stat_user_tables_last_analyze{schemaname="marts"} > 86400
```

- `time()` → unix timestamp now
- `pg_stat_user_tables_last_analyze` → timestamp lần cuối bảng được analyze (VACUUM ANALYZE)
- `> 86400` → > 24h (24*3600)

**💡 Decisions**:
- **2 groups** — infrastructure (hệ thống) vs data_quality (business)
- **Different intervals** — infrastructure 30s (faster), data_quality 1m (less critical)
- **`runbook_url`** annotation → link tới docs khi alert fire
- **severity labels** → route khác nhau (xem alertmanager.yml)

**⚠️ Gotchas**:
- `pg_stat_user_tables_last_analyze` chỉ update khi `VACUUM ANALYZE` chạy. Không phải mỗi lần INSERT.
- `offset 1d` cần Prometheus có 1 ngày data — vừa start sẽ không fire.

---

<a id="alertmanager"></a>
### 📁 monitoring/alertmanager/alertmanager.yml

**🎯 Mục đích**: Route alerts từ Prometheus tới receivers (Slack, email, webhook).

**📥 Input**: Alert events từ Prometheus

**📤 Output**: HTTP webhook tới receivers (hiện tại = localhost:5001, placeholder)

**💻 Code**:
```yaml
global:
  resolve_timeout: 5m

route:
  group_by: ['alertname', 'team']
  group_wait: 10s
  group_interval: 1m
  repeat_interval: 4h
  receiver: 'default'

  routes:
    - match:
        team: data-platform
        severity: critical
      receiver: 'data-platform-critical'
      repeat_interval: 30m

    - match:
        team: data-team
      receiver: 'data-team'

receivers:
  - name: 'default'
    webhook_configs:
      - url: 'http://localhost:5001/'
        send_resolved: true

  - name: 'data-platform-critical'
    # slack_configs:
    #   - api_url: 'https://hooks.slack.com/services/YOUR/WEBHOOK/HERE'
    #     channel: '#data-platform-alerts'
    webhook_configs:
      - url: 'http://localhost:5001/'

inhibit_rules:
  - source_match:
      severity: 'critical'
    target_match:
      severity: 'warning'
    equal: ['alertname', 'team']
```

**Walkthrough**:
- **`route` = tree** — gốc tới `default`, có routes con match theo labels
- **`group_by`** → gộp alerts cùng alertname + team thành 1 notification
- **`group_wait: 10s`** → đợi 10s gom alerts cùng group trước khi gửi
- **`repeat_interval: 4h`** → cùng alert chưa resolve sẽ gửi lại sau 4h
- **`receivers`** — destinations. Hiện tại tất cả gửi tới webhook localhost:5001 (placeholder).
- **`slack_configs` commented** — sẵn sàng uncomment khi có Slack webhook
- **`inhibit_rules`** → nếu có critical fire, suppress warnings cùng alertname/team (giảm noise)

**💡 Decisions**:
- Webhook placeholder thay vì Slack thật — để demo chạy local không cần setup
- `repeat_interval: 30m` cho critical, 4h cho warning → critical urgent hơn
- Inhibit rules → tránh "1 incident, 20 alerts"

**⚠️ Gotchas**:
- **Webhook localhost:5001 không có service nào lắng nghe** → alert sẽ chạy nhưng "drop on floor". Đây là intentional cho demo.
- Khi setup Slack: uncomment + thay webhook URL, restart alertmanager.

---

<a id="grafana-dashboard"></a>
### 📁 monitoring/grafana/dashboards/data_health.json

**🎯 Mục đích**: Pre-built Grafana dashboard "Data Health Overview" — 5 panels theo dõi warehouse.

**📥 Input**: Auto-load khi Grafana start (qua provisioning)

**📤 Output**: Dashboard UI tại http://localhost:3030/d/shopvn-data-health/

**💻 Cấu trúc JSON**:
```json
{
  "title": "ShopVN — Data Health Overview",
  "uid": "shopvn-data-health",
  "panels": [
    {
      "type": "stat",
      "title": "Total Tables in Warehouse",
      "targets": [{"expr": "count(count by (relname) (pg_stat_user_tables_n_live_tup))"}],
      "gridPos": {"h": 4, "w": 6, "x": 0, "y": 0}
    },
    {
      "type": "stat",
      "title": "Total Rows (all tables)",
      "targets": [{"expr": "sum(pg_stat_user_tables_n_live_tup)"}]
    },
    {
      "type": "timeseries",
      "title": "PostgreSQL Active Connections",
      "targets": [{"expr": "pg_stat_database_numbackends{datname=\"warehouse\"}"}]
    },
    {
      "type": "timeseries",
      "title": "Row Count Growth — marts schema",
      "targets": [{"expr": "pg_stat_user_tables_n_live_tup{schemaname=\"marts\"}"}]
    },
    {
      "type": "table",
      "title": "Tables Last Updated",
      "targets": [{"expr": "time() - pg_stat_user_tables_last_analyze{schemaname=~\"marts|staging\"}"}]
    }
  ],
  "refresh": "30s"
}
```

**5 panels**:
1. **Stat: Total Tables** — đếm distinct table names
2. **Stat: Total Rows** — sum across all tables
3. **Timeseries: Active Connections** — graph theo thời gian
4. **Timeseries: Row Count Growth (marts)** — sự tăng trưởng từng bảng marts
5. **Table: Last Updated** — thời gian từ lần analyze cuối

**`gridPos`** = vị trí layout (Grafana grid 24 cột). `h: 4, w: 6` = 4 rows × 6 cols.

**💡 Decisions**:
- JSON format Grafana mặc định — export từ UI dán vào file
- `uid: shopvn-data-health` → cố định để link bookmarkable
- `refresh: 30s` → auto-refresh

**⚠️ Gotchas**:
- Dashboard JSON cực dài (~125 lines), khó sửa manually — sửa trong UI rồi Export → Save JSON.
- `datasource.uid: prometheus` → phải khớp với UID Prometheus datasource trong provisioning (xem dưới).

---

<a id="grafana-provisioning"></a>
### 📁 monitoring/grafana/provisioning/

2 files auto-load khi Grafana start lần đầu:

**`datasources/prometheus.yml`** — Khai báo datasources:
```yaml
apiVersion: 1
datasources:
  - name: Prometheus
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true

  - name: PostgreSQL-Warehouse
    type: postgres
    url: postgres:5432
    user: postgres
    secureJsonData:
      password: postgres
    jsonData:
      database: warehouse
      sslmode: disable
```

- Auto-tạo 2 datasources: Prometheus + PostgreSQL
- `isDefault: true` → Prometheus là default
- Grafana có thể query trực tiếp PostgreSQL (bypass Prometheus) cho 1 số queries

**`dashboards/dashboards.yml`** — Khai báo dashboard provider:
```yaml
apiVersion: 1
providers:
  - name: 'shopvn-dashboards'
    folder: 'ShopVN'
    type: file
    options:
      path: /var/lib/grafana/dashboards
    updateIntervalSeconds: 30
```

- Folder `ShopVN` trong Grafana UI
- Tự load mọi `.json` trong `/var/lib/grafana/dashboards` (mount từ host)
- `updateIntervalSeconds: 30` → check file changes mỗi 30s (hot reload)

**💡 Decisions**:
- Provisioning > UI config — versioned in git, reproducible
- Hot reload → edit JSON, refresh UI thấy ngay

---

<a id="section-9"></a>
# SECTION 9: OPERATIONS

<a id="chaos-monkey"></a>
### 📁 scripts/chaos_monkey.py

**🎯 Mục đích**: Inject lỗi vào data để TEST observability. 6 scenarios giả lập các incident phổ biến.

**📥 Input**:
- CLI args: `--scenario`, `--table`, `--column`, `--severity`, `--confirm`
- PostgreSQL connection

**📤 Output**: Data corrupt theo scenario (DELETE/UPDATE/ALTER trong PostgreSQL)

**🔗 Phụ thuộc vào**: psycopg2

**🎯 Được dùng bởi**:
- User trong demo chaos (`make chaos-null`, etc.)
- Tutorial Phần 8

**💻 6 scenarios**:

**Scenario 1: `drop_rows(table, severity)`**
```python
def drop_rows(conn, table: str, severity: float):
    with conn.cursor() as cur:
        cur.execute(f"SELECT COUNT(*) FROM raw.{table}")
        total = cur.fetchone()[0]
        n_drop = int(total * severity)
        cur.execute(f"""
            DELETE FROM raw.{table}
            WHERE ctid IN (
                SELECT ctid FROM raw.{table}
                ORDER BY RANDOM() LIMIT {n_drop}
            )
        """)
    conn.commit()
```
- **`ctid`** = PostgreSQL internal row identifier (physical position) — dùng để DELETE random rows
- Mô phỏng: source DB lost data

**Scenario 2: `inject_nulls(table, column, severity)`**
```python
cur.execute(f"""
    UPDATE raw.{table}
    SET {column} = NULL
    WHERE ctid IN (
        SELECT ctid FROM raw.{table}
        ORDER BY RANDOM() LIMIT {n_null}
    )
""")
```
- **Đây là scenario chính** dùng trong demo chaos (NULL trên `amount`)
- Mô phỏng: API trả NULL thay vì giá trị

**Scenario 3: `duplicate_rows`**
```python
cur.execute(f"""
    INSERT INTO raw.raw_orders (order_id, ...)
    SELECT {max_id} + ROW_NUMBER() OVER () AS order_id,
           user_id, product_id, ...
    FROM raw.raw_orders
    ORDER BY RANDOM() LIMIT {n_dup}
""")
```
- Copy random rows với new IDs → user thấy 2 đơn giống nhau
- Mô phỏng: retry logic bị bug

**Scenario 4: `schema_drift`**
```python
cur.execute(f"""
    ALTER TABLE raw.{table}
    ADD COLUMN IF NOT EXISTS new_mystery_field VARCHAR(100)
""")
```
- Thêm cột mới chưa được handle
- Mô phỏng: backend deploy cột mới không báo

**Scenario 5: `semantic_drift`**
```python
cur.execute("""
    UPDATE raw.raw_orders
    SET status = 'partial_refund'
    WHERE ctid IN (SELECT ctid FROM raw.raw_orders ORDER BY RANDOM() LIMIT 50)
""")
```
- Set 50 rows status = `partial_refund` (không nằm trong accepted_values)
- Mô phỏng: backend thêm enum value mới

**Scenario 6: `freshness_break`**
```python
cur.execute(f"UPDATE raw.{table} SET ingested_at = NOW() - INTERVAL '48 hours'")
```
- Push timestamp 48h về quá khứ → `dbt source freshness` warn
- Mô phỏng: pipeline bị stuck

**Block: Main + CLI**:
```python
parser.add_argument('--scenario', choices=SCENARIOS, required=True)
parser.add_argument('--severity', type=float, default=0.05)
parser.add_argument('--confirm', action='store_true')
args = parser.parse_args()

if not args.confirm:
    response = input("⚠️ Continue? Type 'yes' to confirm: ")
    if response.lower() != 'yes':
        sys.exit(0)

# Dispatch theo scenario
if args.scenario == 'drop_rows':
    drop_rows(conn, args.table, args.severity)
elif ...
```

**💡 Decisions**:
- **Interactive confirmation** mặc định — tránh user run nhầm
- **`--confirm` flag** → skip prompt (cho Makefile / CI)
- **Severity float** → flexibility (0.05 = 5%, 0.3 = 30%)
- **Print MTTD hint** sau khi inject: "Wait for next pipeline run, check Slack/Airflow for alerts"

**⚠️ Gotchas**:
- KHÔNG có "undo" tự động — phải recover manually (xem comments cuối main)
- `drop_rows` → cần re-run faker để có lại data
- `schema_drift` → cần `ALTER TABLE DROP COLUMN`

---

<a id="quick-check"></a>
### 📁 scripts/quick_check.sh

**🎯 Mục đích**: Bash script smoke test — verify project setup OK.

**📥 Input**: User chạy `bash scripts/quick_check.sh`

**📤 Output**: In ra check list ✅/❌ trên terminal

**💻 Highlights**:
```bash
echo "[1/6] Checking Docker..."
if ! command -v docker &> /dev/null; then
    echo "  ❌ Docker not installed"
    exit 1
fi

echo "[3/6] Checking containers..."
containers=("shopvn-postgres" "shopvn-airflow-web" ...)
for c in "${containers[@]}"; do
    if docker ps --format '{{.Names}}' | grep -q "^${c}$"; then
        echo "  ✅ $c"
    else
        echo "  ❌ $c (not running)"
    fi
done

echo "[5/6] Checking Airflow..."
if curl -sf -u admin:admin http://localhost:8080/health > /dev/null; then
    echo "  ✅ Airflow responsive"
fi
```

- 6 checks: Docker installed → Compose → Containers running → PostgreSQL responsive → Airflow API → Marquez API
- `&> /dev/null` → ignore output
- `grep -q` → silent grep, exit code thể hiện match

**💡 Decisions**: Plain bash, không cần install gì thêm

**⚠️ Gotchas**:
- Script reference `localhost:8080` cho Airflow — cần update thành `8082`
- Trên Windows cần Git Bash (PowerShell không chạy được bash syntax)

---

<a id="section-10"></a>
# SECTION 10: DOCUMENTATION FILES

### 📁 README.md
**Mục đích**: Quick start guide. Mở đầu repo, cho người mới biết project là gì + cách start.
**Nội dung**: Architecture overview, stack table, quick start 6 steps, folder structure, demo scenarios, troubleshooting cơ bản, roadmap.

### 📁 HUONG_DAN_HOC_PROJECT.md (~14k từ)
**Mục đích**: Tài liệu **LÝ THUYẾT** cho fresher. Giải thích concepts từ A-Z.
**Nội dung**: 10 phần — Data Engineering fundamentals, vấn đề observability, 5 trụ cột, kiến trúc, 10 tools deep-dive, khái niệm sâu (SCD/CDC/SLA), end-to-end walkthrough, learning path 12 tuần, glossary, FAQ.

### 📁 HUONG_DAN_CHAY_PROJECT.md (~7k từ)
**Mục đích**: Tài liệu **HÀNH ĐỘNG** — co-pilot guide đi từng bước.
**Nội dung**: 12 phần + 3 appendices — pre-flight, khởi động stack, seed, dbt, Airflow UI, Marquez, Prometheus/Grafana, demo chaos, khám phá SQL, cleanup, troubleshooting, next steps.

### 📁 HUONG_DAN_FILE_BY_FILE.md (đây)
**Mục đích**: Tài liệu **REFERENCE** — tra cứu từng file.

### 📁 docs/DEMO.md
**Mục đích**: 5 demo scenarios chi tiết (happy path, silent failure, schema drift, semantic drift, lineage trace).

### 📁 docs/RUNTIME_NOTES.md
**Mục đích**: 10 issues + fixes phát hiện khi chạy thực tế. Tra cứu khi gặp lỗi.

---

<a id="appendix-a"></a>
# APPENDIX A: Sơ đồ Data Flow chi tiết

```
                        ┌───────────────────────┐
                        │ Python Faker library  │ (Python package)
                        └───────────┬───────────┘
                                    │ import
                                    ▼
   ┌────────────────────────┐   ┌──────────────────────────┐
   │ initial_seed DAG       │──▶│ faker_shopvn.py          │
   │ (manual trigger)       │   │ - generate_users()       │
   └────────────────────────┘   │ - generate_products()    │
                                │ - generate_orders()      │
   ┌────────────────────────┐   └────────────┬─────────────┘
   │ etl_daily_orders DAG   │                │ INSERT INTO
   │ Task 1: generate_data  │                ▼
   │                        │   ┌────────────────────────────────┐
   │ Task 2-5: dbt run/test │   │ PostgreSQL → DB warehouse      │
   │                        │   │                                │
   │ Task 6: ge_validate    │   │ Schema: raw                    │
   │ Task 7: log_success    │   │   ├─ raw_users    (Faker fills)│
   └─┬──────────────────────┘   │   ├─ raw_products              │
     │                          │   └─ raw_orders                │
     │ subprocess               │                                │
     ▼                          │ Schema: marts_staging          │
   ┌──────────────────────┐     │   ├─ stg_users    (view)       │
   │ daily_increment.py   │────▶│   ├─ stg_products (view)       │
   │ - INSERT to raw_orders     │   └─ stg_orders   (view)       │
   └──────────────────────┘     │                                │
                                │ Schema: marts_marts            │
                                │   ├─ dim_users    (table)      │
                                │   ├─ fct_orders   (table)      │
                                │   └─ mart_revenue_daily        │
                                │                                │
                                │ Schema: metadata               │
                                │   └─ pipeline_runs             │
                                └──────────────┬─────────────────┘
                                               │
                            ┌──────────────────┼──────────────────┐
                            │                  │                  │
                            ▼                  ▼                  ▼
                  ┌──────────────────┐  ┌────────────────┐  ┌──────────────┐
                  │ Postgres exporter│  │ ge_validate    │  │ dbt test     │
                  │ (sidecar)        │  │ (in DAG)       │  │ (in DAG)     │
                  └────────┬─────────┘  └────────┬───────┘  └──────┬───────┘
                           │                    │                  │
                           ▼                    ▼                  ▼
                  ┌──────────────────┐  ┌────────────────────────────────┐
                  │ Prometheus       │  │ Pass / Fail → DAG state        │
                  │ (mỗi 15s scrape) │  │ Fail → next task SKIPPED       │
                  └────────┬─────────┘  └─────────────────┬──────────────┘
                           │                              │ if fail
                           ▼                              ▼
                  ┌──────────────────┐         ┌──────────────────────┐
                  │ Grafana          │         │ Alertmanager         │
                  │ dashboards       │         │ → webhook/Slack      │
                  └──────────────────┘         └──────────────────────┘

   Song song (cross-cutting):
   
   ┌────────────────────┐
   │ All Airflow tasks  │──── OpenLineage events ──▶ ┌─────────────┐
   │ (auto-emit)        │                            │ Marquez     │
   └────────────────────┘                            │ (UI 3000)   │
                                                     └─────────────┘
```

---

<a id="appendix-b"></a>
# APPENDIX B: "Who Produces What" Table

| File / Component | Output (tables/files/events) | Consumer |
|------------------|------------------------------|----------|
| `postgres/init/01-create-databases.sh` | DBs airflow/warehouse/marquez + users airflow/marquez | Airflow, Marquez |
| `postgres/init/02-warehouse-schemas.sql` | 4 schemas + 5 tables (raw_*, metadata.*) | All downstream |
| `faker_shopvn.py` | rows in raw.raw_users, raw.raw_products, raw.raw_orders | dbt sources, ge_validate |
| `daily_increment.py` | rows in raw.raw_orders (daily) | Same as above |
| `stg_users.sql` | view marts_staging.stg_users | dim_users, fct_orders, GE suite |
| `stg_products.sql` | view marts_staging.stg_products | fct_orders |
| `stg_orders.sql` | view marts_staging.stg_orders | dim_users, fct_orders, ge_validate |
| `dim_users.sql` | table marts_marts.dim_users | Dashboard queries, ML training |
| `fct_orders.sql` | table marts_marts.fct_orders | mart_revenue_daily, dashboard |
| `mart_revenue_daily.sql` | table marts_marts.mart_revenue_daily | Grafana, dashboards, ge_validate |
| `revenue_within_3_sigma.sql` | Test result (PASS/WARN) | DAG state |
| `etl_daily_orders.py` | DAG runs, log in metadata.pipeline_runs, OpenLineage events | Airflow scheduler, Marquez |
| `postgres-exporter` (Docker) | Prometheus metrics endpoint `/metrics:9187` | Prometheus |
| Prometheus | Alert events | Alertmanager |
| Alertmanager | Webhook calls | Slack/email/webhook receiver |
| Marquez | Lineage graph + API | UI users, downstream tools |

---

<a id="appendix-c"></a>
# APPENDIX C: "Who Reads What" Table

| Consumer | Reads from | Through what mechanism |
|----------|-----------|------------------------|
| `faker_shopvn.py` | (writes only) | - |
| `daily_increment.py` | raw.raw_users (MAX user_id), raw.raw_products (MAX product_id), raw.raw_orders (MAX order_id) | psycopg2 SELECT |
| dbt sources | raw.raw_* tables | `{{ source('raw', 'raw_orders') }}` in models |
| stg_*.sql models | raw.raw_* | `source()` macro |
| dim_users.sql | stg_users, stg_orders | `{{ ref('stg_users') }}` |
| fct_orders.sql | stg_orders, stg_users, stg_products | `ref()` |
| mart_revenue_daily.sql | fct_orders | `ref()` |
| `etl_daily_orders.py` (DAG) | postgres (warehouse) via Airflow Connection `warehouse` | `PostgresHook(conn_id='warehouse')` |
| `ge_validate` task | raw.raw_orders + marts_staging.stg_orders + marts_marts.mart_revenue_daily | PostgresHook SQL queries |
| Postgres exporter | `pg_stat_*` system views in DB warehouse | DATA_SOURCE_NAME env |
| Prometheus | postgres-exporter:9187/metrics | HTTP scrape |
| Grafana panels | Prometheus + PostgreSQL | datasources provisioning |
| Alertmanager | Prometheus alerts | HTTP push |
| Marquez | OpenLineage events | HTTP POST `/api/v1/lineage` |
| `chaos_monkey.py` | raw.raw_orders | psycopg2 UPDATE/DELETE/ALTER |

---

<a id="appendix-d"></a>
# APPENDIX D: Dependency Map (Khi sửa file X, file nào ảnh hưởng?)

```
docker-compose.yml      → ALL services
  ↓ mount paths
  postgres/init/*       → Database structure
  airflow/dags/*        → Airflow DAGs
  dbt/*                 → dbt project
  great_expectations/*  → GE suites
  monitoring/*          → Prometheus + Grafana + Alertmanager
  data_generator/*      → Available trong Airflow container

postgres/init/02-warehouse-schemas.sql
  ↓ defines tables
  faker_shopvn.py       → MUST match column structure
  daily_increment.py    → MUST match
  dbt sources.yml       → MUST list all source tables
  ge_validate queries   → MUST use correct schema/table names

faker_shopvn.py
  ↓ produces data
  All dbt models        → Hoạt động trên data này
  ge_validate           → Check data

dbt/dbt_project.yml
  ↓ defines schemas
  All dbt models        → Materialize vào schemas
  ge_validate queries   → Phải biết schema name (marts_staging, marts_marts)
  Grafana dashboard     → Query đúng schema

stg_orders.sql
  ↓ Critical filter
  fct_orders.sql        → Sử dụng stg_orders
  dim_users.sql         → Sử dụng stg_orders cho aggregations
  ge_validate STG checks → Query stg_orders

fct_orders.sql
  ↓
  mart_revenue_daily.sql → Aggregate từ fct_orders

etl_daily_orders.py
  ↓ orchestrate
  generate_data → daily_increment.py
  dbt run → dbt project
  ge_validate → GE-like inline checks
  log_success → metadata.pipeline_runs
```

---

# 🎉 KẾT THÚC TÀI LIỆU

Bạn vừa có **reference encyclopedia** cho project. Mở doc này khi:
- Click vào 1 file lạ → tra theo path
- Sửa 1 file → check Appendix D xem files nào ảnh hưởng
- Debug bug → check Appendix B/C xem data đi đâu

## Ecosystem 4 docs hoàn chỉnh

```
HUONG_DAN_HOC_PROJECT.md    ── Học LÝ THUYẾT (concept)
HUONG_DAN_CHAY_PROJECT.md   ── Học HÀNH ĐỘNG (step-by-step)
HUONG_DAN_FILE_BY_FILE.md   ── REFERENCE (per-file lookup)  ← bạn đang đọc
docs/RUNTIME_NOTES.md       ── TROUBLESHOOTING (issue log)
```

Khi nào dùng cái nào:
- Mới bắt đầu → **HUONG_DAN_HOC**
- Muốn chạy thử → **HUONG_DAN_CHAY**
- Đã chạy, cần sửa code → **HUONG_DAN_FILE_BY_FILE** (cái này)
- Gặp lỗi → **RUNTIME_NOTES**

---

*Tutorial version: 1.0 | Last updated: 2026-06-16*



