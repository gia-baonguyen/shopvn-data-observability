# ShopVN — Data Observability & Quality Platform

> **Production-grade data platform** featuring end-to-end observability, data lineage, quality enforcement, governance, and chaos engineering — all running on Docker Compose.

> ✅ **Tested & Verified** — Full E2E run completed. See [docs/RUNTIME_NOTES.md](docs/RUNTIME_NOTES.md) for 10 issues + fixes discovered during real execution.

[![Stack](https://img.shields.io/badge/stack-Airflow%20%7C%20dbt%20%7C%20Kafka%20%7C%20Marquez%20%7C%20Prometheus-blue)]()
[![CDC](https://img.shields.io/badge/CDC-Debezium%20%7C%20MySQL%20→%20PostgreSQL-orange)]()
[![Governance](https://img.shields.io/badge/governance-PII%20Masking%20%7C%20GDPR%20%7C%20Audit-purple)]()
[![License](https://img.shields.io/badge/license-MIT-green)]()

---

## Table of Contents

- [Overview](#-overview)
- [Architecture](#-architecture)
- [Tech Stack](#-tech-stack)
- [Key Metrics & Results](#-key-metrics--results)
- [Quick Start](#-quick-start)
- [Project Structure](#-project-structure)
- [Data Model](#-data-model)
- [Services & Ports](#-services--ports)
- [Demo Scenarios](#-demo-scenarios)
- [Data Contracts Platform](#-data-contracts-platform)
- [Data Governance](#-data-governance)
- [Chaos Engineering](#-chaos-engineering)
- [Common Commands](#-common-commands)
- [Troubleshooting](#-troubleshooting)
- [Documentation](#-documentation)
- [License](#-license)

---

## 🎯 Overview

ShopVN is an end-to-end data platform simulating a **data warehouse for an e-commerce company** with full production-grade capabilities:

| Layer | Capability | Tools |
|-------|-----------|-------|
| **Ingestion** | Batch seed + real-time CDC | Python Faker, Debezium, Kafka |
| **Orchestration** | DAG scheduling & pipeline control | Apache Airflow |
| **Transformation** | Medallion architecture (raw → staging → marts) | dbt |
| **Quality** | Automated data validation & contract enforcement | Great Expectations, dbt tests |
| **Lineage** | Full data flow tracking across all pipelines | OpenLineage, Marquez |
| **Monitoring** | Metrics collection, dashboards, alerting | Prometheus, Grafana, Alertmanager |
| **Streaming** | Real-time event pipeline with schema enforcement | Kafka (KRaft), Confluent Schema Registry, Avro |
| **Governance** | PII detection, masking views, audit logging | YAML contracts, PostgreSQL audit triggers |
| **Compliance** | GDPR right-to-be-forgotten, policy engine | GDPR Service, Compliance UI |
| **Chaos Engineering** | Fault injection & observability validation | Chaos Service, Telegram alerts |
| **Alerting** | Real-time notifications | Telegram Bot, Alertmanager |
| **Tracing** | Distributed tracing across microservices | OpenTelemetry, Jaeger |

All **20+ services** orchestrated via a single `docker compose up -d` command.

---

## 🏗 Architecture

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                           DATA SOURCES                                      │
│                                                                              │
│  ┌───────────────┐     ┌───────────────────┐     ┌────────────────────┐      │
│  │ Python Faker  │     │ MySQL OLTP        │     │ Kafka Producers    │      │
│  │ (Batch Seed)  │     │ (App Simulation)  │     │ (JSON / Avro)      │      │
│  └───────┬───────┘     └────────┬──────────┘     └─────────┬──────────┘      │
│          │                      │                          │                 │
└──────────┼──────────────────────┼──────────────────────────┼─────────────────┘
           │                      │                          │
           ▼                      ▼                          ▼
┌──────────────────┐   ┌──────────────────┐      ┌────────────────────┐
│ PostgreSQL       │   │ Debezium CDC     │      │ Kafka (KRaft)      │
│ (Direct Insert)  │   │ MySQL → Kafka    │      │ + Schema Registry  │
│                  │   │ binlog streaming │      │ (Avro validation)  │
└────────┬─────────┘   └────────┬─────────┘      └─────────┬──────────┘
         │                      │                           │
         │                      └───────────┬───────────────┘
         │                                  │
         │                      ┌───────────▼──────────┐
         │                      │ CDC / Avro Consumers │
         │                      │ (Python workers)     │
         │                      └───────────┬──────────┘
         │                                  │
         ▼                                  ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│                     POSTGRESQL WAREHOUSE                                     │
│                                                                              │
│  ┌─────────────┐    ┌──────────────┐    ┌───────────────┐                   │
│  │  raw.*      │───▶│  staging.*   │───▶│  marts.*      │                   │
│  │  (Bronze)   │    │  (Silver)    │    │  (Gold)       │                   │
│  └─────────────┘    └──────────────┘    └───────────────┘                   │
│  + raw.raw_events   + audit.*          + governance views                    │
│                     + chaos_log.*                                            │
└──────────┬───────────────────────────────────────────────────────────────────┘
           │
     ┌─────┼──────────────────────────────────────────────┐
     │     │           OBSERVABILITY LAYER                │
     │     ▼                                              │
     │  ┌──────────────────┐  ┌─────────────────────┐    │
     │  │ Great Expectations│  │ dbt Tests           │    │
     │  │ (Data Quality)   │  │ (Schema + Business) │    │
     │  └──────────────────┘  └─────────────────────┘    │
     │                                                    │
     │  ┌──────────────────┐  ┌─────────────────────┐    │
     │  │ OpenLineage      │  │ Prometheus          │    │
     │  │ → Marquez        │  │ → Grafana           │    │
     │  │ (Data Lineage)   │  │ (Metrics/Dashboards)│    │
     │  └──────────────────┘  └─────────────────────┘    │
     │                                                    │
     │  ┌──────────────────┐  ┌─────────────────────┐    │
     │  │ Jaeger (OTel)    │  │ Alertmanager        │    │
     │  │ (Dist. Tracing)  │  │ → Telegram Bridge   │    │
     │  └──────────────────┘  └─────────────────────┘    │
     └────────────────────────────────────────────────────┘
```

---

## 📦 Tech Stack

### Core Infrastructure

| Component | Tool | Version | Role |
|-----------|------|---------|------|
| Orchestration | Apache Airflow | 2.8.1 | DAG scheduling, pipeline orchestration |
| Warehouse | PostgreSQL | 15 | Analytical data storage (medallion architecture) |
| OLTP Source | MySQL | 8.0 | Transactional database simulation |
| Transformation | dbt | 1.7.4 | SQL-based data transformations |
| Container | Docker Compose | - | Multi-service orchestration |

### Streaming & CDC

| Component | Tool | Version | Role |
|-----------|------|---------|------|
| Message Broker | Apache Kafka | 7.5.0 (KRaft) | Event streaming (no Zookeeper) |
| Schema Registry | Confluent Schema Registry | 7.5.0 | Avro schema enforcement (shift-left validation) |
| CDC | Debezium | 2.5 | MySQL binlog → Kafka replication |

### Observability

| Component | Tool | Version | Role |
|-----------|------|---------|------|
| Data Quality | Great Expectations | 0.18.8 | Automated data validation suites |
| Data Quality+ | dbt tests + dbt_expectations | - | Schema & business rule testing |
| Data Lineage | OpenLineage + Marquez | 0.45.0 | End-to-end data flow tracking |
| Metrics | Prometheus | 2.49.1 | Time-series metrics collection |
| Dashboards | Grafana | 10.3.1 | Visualization & alerting dashboards |
| Alerting | Alertmanager | 0.26.0 | Alert routing & notification |
| Tracing | Jaeger | 1.55 | Distributed tracing (OpenTelemetry) |

### Platform Services

| Service | Port | Role |
|---------|------|------|
| Telegram Bridge | 8088 | Webhook → Telegram Bot notifications |
| DataOps Bot | 8090 | Interactive Telegram assistant (runbooks + Gemini fallback) |
| Compliance UI | 8093 | Dashboard for DPO/auditor (PII inventory, audit logs, lineage) |
| GDPR Service | 8094 | Right-to-be-forgotten API (BVDLCN Art.16 / GDPR Art.17) |
| Contract Registry | 8089 | Data contracts browser UI |
| Chaos Service | 8095 | Fault injection engine |
| CDC Lag Exporter | 9188 | MySQL ↔ PostgreSQL replication lag metrics |

---

## 📈 Key Metrics & Results

| Metric | Value |
|--------|-------|
| CDC Replication Latency | **p50: 3ms, p95: 7ms** (sub-10ms) |
| Daily Lineage Events | **36,000+ events** tracked on Marquez |
| Root-Cause Investigation Time | **< 60 seconds** via lineage graph |
| Chaos MTTD (Mean Time to Detect) | **< 60 seconds** via Telegram alerts |
| Users Seeded | **1,000+** synthetic user profiles |
| Orders Generated | **6,900+** order records |
| Total Docker Services | **20+** containers |

---

## 🚀 Quick Start

### Prerequisites

- Docker Desktop (Windows/Mac/Linux)
- **8GB+ RAM** recommended
- **10GB+ disk** free space
- Python 3.10+ (for CLI tools outside containers)

### Step 1: Clone & Configure

```bash
git clone https://github.com/gia-baonguyen/shopvn-data-observability.git
cd shopvn-data-observability

# Copy environment template
cp .env.example .env
# Edit .env to set TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, GEMINI_API_KEY (optional)
```

### Step 2: Start the Stack

```bash
make up
# Or directly:
docker compose up -d
```

> ⏳ Wait ~60 seconds for Airflow initialization. Check with `make ps`.

### Step 3: Seed Data

```bash
# Seed PostgreSQL warehouse (batch)
make seed

# Seed MySQL OLTP source (for CDC)
make mysql-seed
```

### Step 4: Install dbt Packages

```bash
make dbt-deps
```

### Step 5: Run First Pipeline

```bash
make pipeline
```

Or trigger DAG `etl_daily_orders` from [Airflow UI](http://localhost:8082).

### Step 6: Start CDC Streaming

```bash
# Insert new orders into MySQL
make mysql-orders

# Consume CDC events → PostgreSQL warehouse
make cdc-consume
```

### Step 7: Open Dashboards

```bash
make urls
```

---

## 📁 Project Structure

```
shopvn-data-observability/
├── README.md
├── docker-compose.yml              # 20+ services definition
├── Makefile                         # 80+ automation commands
├── .env.example                     # Environment variables template
│
├── airflow/
│   ├── dags/
│   │   ├── etl_daily_orders.py     # Main ETL pipeline DAG
│   │   ├── initial_seed.py         # One-time data seeding DAG
│   │   ├── chaos_hourly.py         # Scheduled chaos experiments
│   │   └── contracts_sla_check.py  # SLA monitoring DAG
│   ├── logs/                       # Auto-generated logs
│   ├── plugins/
│   └── config/
│
├── contracts/                       # Data Contracts (YAML)
│   ├── orders.contract.yml
│   ├── products.contract.yml
│   ├── users.contract.yml
│   ├── _schema/                    # JSON Schema for validation
│   └── _generated/                 # Auto-generated artifacts
│
├── data_generator/                  # Synthetic data generators
│   ├── faker_shopvn.py             # PostgreSQL batch seeder
│   ├── faker_mysql.py              # MySQL OLTP seeder
│   ├── daily_increment.py          # Daily incremental data
│   ├── kafka_producer.py           # JSON event producer
│   ├── kafka_producer_avro.py      # Avro event producer (schema-enforced)
│   ├── kafka_consumer.py           # JSON event consumer
│   ├── kafka_consumer_avro.py      # Avro event consumer
│   ├── cdc_consumer_mysql.py       # Debezium CDC consumer
│   └── cdc_latency_test.py         # CDC latency benchmarking
│
├── dbt/
│   ├── dbt_project.yml
│   ├── profiles.yml
│   ├── packages.yml
│   ├── models/
│   │   ├── staging/                # Silver layer (cleaned data)
│   │   │   ├── stg_users.sql
│   │   │   ├── stg_products.sql
│   │   │   ├── stg_orders.sql
│   │   │   ├── sources.yml
│   │   │   └── schema.yml
│   │   └── marts/                  # Gold layer (business models)
│   │       ├── dim_users.sql       # User dimension + lifetime stats
│   │       ├── fct_orders.sql      # Order fact table
│   │       ├── mart_revenue_daily.sql  # Daily revenue aggregation
│   │       └── schema.yml
│   ├── tests/
│   │   └── revenue_within_3_sigma.sql  # Statistical anomaly test
│   └── target_static/             # Pre-built artifacts for reference
│
├── debezium/
│   └── connector-configs/
│       └── mysql-connector.json    # MySQL CDC connector config
│
├── governance/                      # Data Governance Framework
│   ├── CLASSIFICATIONS.md          # PII classification taxonomy
│   ├── FLOW.md                     # Governance implementation guide
│   ├── policies/                   # Policy definitions (YAML)
│   │   ├── audit-required.yml
│   │   ├── gdpr-staleness.yml
│   │   ├── masking-coverage.yml
│   │   └── no-pii-in-marts.yml
│   └── _generated/                 # Auto-generated masking views
│
├── great_expectations/
│   ├── great_expectations.yml
│   ├── expectations/               # Validation suites
│   │   ├── stg_orders_suite.json
│   │   ├── stg_users_suite.json
│   │   ├── raw_events_suite.json
│   │   ├── orders_contract_suite.json
│   │   ├── products_contract_suite.json
│   │   └── users_contract_suite.json
│   ├── checkpoints/
│   │   └── daily_checkpoint.yml
│   └── runner.py                   # CLI runner for GE suites
│
├── kafka/
│   └── schemas/
│       ├── event.avsc              # Avro schema definition
│       └── register_payload.json   # Schema Registry payload
│
├── monitoring/
│   ├── prometheus/
│   │   ├── prometheus.yml          # Scrape configuration
│   │   └── rules.yml               # Alert rules
│   ├── grafana/
│   │   ├── dashboards/
│   │   │   ├── data_health.json    # Data quality dashboard
│   │   │   └── cdc_lag.json        # CDC latency dashboard
│   │   └── provisioning/
│   ├── alertmanager/
│   │   └── alertmanager.yml        # Alert routing config
│   ├── telegram_bridge/            # Webhook → Telegram notifications
│   └── cdc_lag_exporter/           # MySQL ↔ PG lag Prometheus exporter
│
├── mysql/
│   └── init/
│       ├── 01-app-schema.sql       # OLTP schema with constraints
│       └── 02-debezium-user.sql    # CDC replication user
│
├── postgres/
│   └── init/
│       ├── 01-create-databases.sh  # Multi-database setup
│       ├── 02-warehouse-schemas.sql
│       ├── 03-events-table.sql
│       ├── 04-add-updated-at.sql
│       ├── 05-audit-schema.sql     # Audit logging tables
│       ├── 06-audit-triggers.sql   # PII access tracking
│       ├── 07-governance-roles.sql # Role-based access control
│       └── 08-chaos-schema.sql     # Chaos experiment logging
│
├── scripts/
│   ├── chaos_monkey.py             # CLI chaos injection tool
│   ├── cdc_latency_test.py         # CDC benchmarking
│   ├── backfill_updated_at.sql
│   └── quick_check.sh
│
├── services/                        # Microservices (FastAPI)
│   ├── _shared/                    # Shared OTel instrumentation
│   ├── chaos_service/              # Fault injection engine
│   ├── compliance_ui/              # Governance dashboard (Jinja2)
│   ├── contract_registry/          # Data contracts browser
│   ├── dataops_bot/                # Telegram bot (runbooks + LLM)
│   └── gdpr_service/               # Right-to-be-forgotten API
│
├── tools/                           # CLI tooling
│   ├── contracts/                  # Contract validation, diffing, publishing
│   ├── governance/                 # PII detection, masking, policy checks
│   └── lineage/                    # OpenLineage event emitters
│
└── docs/
    ├── DEMO.md                     # Demo walkthrough
    └── RUNTIME_NOTES.md            # Real-world issues & fixes
```

---

## 📊 Data Model

### Source Layer (Bronze)

| Table | Source | Description |
|-------|--------|-------------|
| `raw.raw_users` | Faker → PostgreSQL | Synthetic user profiles (email, phone, country) |
| `raw.raw_products` | Faker → PostgreSQL | Product catalog (name, category, price) |
| `raw.raw_orders` | Faker → PostgreSQL | Order transactions (user, product, amount, status) |
| `raw.raw_events` | Kafka consumers | Streaming events (page views, clicks, purchases) |

### Staging Layer (Silver — dbt)

| Model | Transformations |
|-------|----------------|
| `stg_users` | Lowercase email, validate format, dedup |
| `stg_products` | Filter price > 0, normalize categories |
| `stg_orders` | Filter amount > 0, join validations |

### Marts Layer (Gold — dbt)

| Model | Business Purpose |
|-------|-----------------|
| `dim_users` | User dimension with lifetime value, order count, tier |
| `fct_orders` | Enriched order fact table with user + product details |
| `mart_revenue_daily` | Daily revenue by country, user tier, product category |

---

## 🌐 Services & Ports

| Service | URL | Credentials |
|---------|-----|-------------|
| Airflow UI | http://localhost:8082 | `admin` / `admin` |
| Marquez UI (Lineage) | http://localhost:3000 | — |
| Marquez API | http://localhost:5000 | — |
| Grafana | http://localhost:3030 | `admin` / `admin` |
| Prometheus | http://localhost:9090 | — |
| Alertmanager | http://localhost:9093 | — |
| Jaeger UI (Tracing) | http://localhost:16686 | — |
| Kafka (external) | localhost:9092 | — |
| Schema Registry | http://localhost:8081 | — |
| Debezium Connect | http://localhost:8083 | — |
| Telegram Bridge | http://localhost:8088 | — |
| Contract Registry UI | http://localhost:8089 | — |
| DataOps Bot | http://localhost:8090 | — |
| Compliance UI | http://localhost:8093 | — |
| GDPR Service | http://localhost:8094 | — |
| Chaos Service | http://localhost:8095 | — |
| PostgreSQL | localhost:5432 | `postgres` / `postgres` |
| MySQL | localhost:3306 | `app` / `app` |
| CDC Lag Exporter | http://localhost:9188 | — |

---

## 🎬 Demo Scenarios

### Demo 1: Full ETL Pipeline

```bash
make seed          # Seed 1K users, 200 products, 500 orders/day × 30 days
make dbt-deps      # Install dbt packages
make pipeline      # Trigger etl_daily_orders DAG
```

Verify in [Airflow UI](http://localhost:8082): all tasks green.
Explore lineage in [Marquez UI](http://localhost:3000): graph `raw → staging → marts`.

### Demo 2: Real-Time CDC Pipeline

```bash
make mysql-seed         # Seed MySQL OLTP
make mysql-orders       # Insert 500 new orders
make cdc-consume        # Stream CDC events → PostgreSQL warehouse
```

Monitor replication latency: `make debezium-status`.

### Demo 3: Kafka Streaming (Avro)

```bash
make avro-produce       # Produce 1000 Avro events (schema-validated)
make avro-produce-bad   # Demo: 20 bad events → Schema Registry REJECTS
make avro-consume       # Consume → PostgreSQL
```

### Demo 4: Chaos Engineering

```bash
make chaos-up           # Start chaos service
make chaos-trigger      # Run random experiment
make chaos-history      # View experiment history
```

Legacy CLI chaos:
```bash
make chaos-drop         # Drop 5% rows from orders
make chaos-null         # NULL injection to amount column
make chaos-drift        # Schema drift (add column)
make chaos-semantic     # Semantic drift (new enum value)
```

### Demo 5: Data Governance

```bash
make governance-scan              # Scan all databases for PII
make governance-views-generate    # Generate masked views from contracts
make governance-views-apply       # Apply roles + masking views
make governance-demo-roles        # Compare: admin vs analyst vs ml_engineer
```

### Demo 6: GDPR Right-to-be-Forgotten

```bash
make gdpr-up            # Start GDPR service
make otel-demo          # Trigger forget request → distributed trace
```

View trace at [Jaeger UI](http://localhost:16686/search?service=shopvn-gdpr-service).

### Demo 7: Compliance Dashboard

Open [Compliance UI](http://localhost:8093) to view:
- PII inventory across all databases
- Audit log of PII data access
- Policy violations dashboard
- Data lineage visualization
- GDPR request tracking

### Demo 8: Data Quality

```bash
make dbt-test           # Run all dbt tests
make ge-check           # Run all Great Expectations suites
make ge-orders          # Run orders-specific suite
```

---

## 📜 Data Contracts Platform

YAML-based contracts define schema, quality rules, SLAs, and governance for every dataset:

```yaml
# contracts/orders.contract.yml (example)
dataset: orders
owner: data-engineering
sla:
  freshness: 1h
  completeness: 99.5%
columns:
  - name: order_id
    type: integer
    constraints: [not_null, unique]
  - name: email
    pii: true
    masking: partial_mask
```

**Contract workflow:**

```bash
make contracts-validate   # Validate against JSON schema + MySQL
make contracts-diff       # Compare working copy vs git HEAD
make contracts-generate   # Generate Avro schemas, dbt sources, GE suites
make contracts-publish    # Publish to Schema Registry
make contracts-ui         # Browse at http://localhost:8089
```

---

## 🛡 Data Governance

The governance framework implements 6 layers:

| Layer | Feature | Tool |
|-------|---------|------|
| **A** | PII Detection | Automated scan across MySQL + PostgreSQL |
| **B** | Audit Logging | PostgreSQL triggers track all PII access |
| **C** | Masking Views | Role-based data masking (admin / analyst / ml_engineer) |
| **D** | GDPR Service | Right-to-be-forgotten cascade (MySQL → PG → Telegram) |
| **E** | Policy Engine | YAML policy checks → violation tracking |
| **F** | Compliance UI | Dashboard for DPO/auditor review |

### Quality Checks Coverage

| Table | dbt Tests | Great Expectations | Total |
|-------|-----------|---------------------|-------|
| stg_users | 4 | 6 | 10 |
| stg_products | 3 | — | 3 |
| stg_orders | 7 | 12 | 19 |
| dim_users | 4 | — | 4 |
| fct_orders | 4 | — | 4 |
| mart_revenue_daily | 4 | — | 4 |
| raw_events | — | suite | suite |
| **Total** | **26+** | **18+** | **44+** |

---

## 💥 Chaos Engineering

The platform includes a built-in fault injection framework to validate observability:

| Experiment | What it does | Detection |
|-----------|-------------|-----------|
| `drop_rows` | Randomly delete 5% of order rows | GE row count test fails |
| `inject_nulls` | Set amount = NULL for 10% of rows | dbt not_null test fails |
| `duplicate_rows` | Insert duplicate orders | dbt unique test fails |
| `schema_drift` | Add unexpected column | dbt schema test warning |
| `semantic_drift` | Introduce invalid enum values | GE accepted_values fails |
| `freshness_break` | Stale data (no new rows) | Prometheus freshness alert |
| `kafka_pause_consumer` | Pause CDC consumer | CDC lag exporter → Grafana alert |

All experiments are logged to `chaos_log.*` tables and reported via Telegram with **MTTD < 60 seconds**.

---

## 🔧 Common Commands

```bash
# ── Lifecycle ──
make up                # Start all services
make down              # Stop all services
make restart           # Restart all services
make clean             # Remove everything + volumes (DESTRUCTIVE)
make ps                # List running containers
make logs              # Tail all logs
make urls              # Print all service URLs
make status            # Health check all services

# ── Data ──
make seed              # Seed PostgreSQL (1K users, 200 products)
make mysql-seed        # Seed MySQL OLTP
make mysql-orders      # Insert 500 new orders (CDC source)
make pipeline          # Trigger ETL pipeline

# ── dbt ──
make dbt-deps          # Install packages
make dbt-run           # Run all models
make dbt-test          # Run all tests
make dbt-docs          # Serve dbt docs at :8000

# ── Quality ──
make ge-check          # Run all GE suites
make ge-orders         # Run orders suite
make ge-users          # Run users suite
make ge-events         # Run events suite

# ── Kafka ──
make avro-produce      # Produce 1000 Avro events
make avro-consume      # Consume Avro → PostgreSQL
make kafka-topics      # List all Kafka topics

# ── CDC ──
make cdc-consume       # Stream CDC events → warehouse
make debezium-status   # Check connector status
make cdc-topics        # List CDC topics

# ── Governance ──
make governance-scan   # Detect PII across databases
make policy-check      # Run all policy checks
make compliance-up     # Start compliance dashboard

# ── Chaos ──
make chaos-up          # Start chaos service
make chaos-trigger     # Run random experiment
make chaos-drop        # Drop rows scenario
make chaos-null        # NULL injection scenario

# ── Telegram ──
make telegram-test     # Send test message
make bot-up            # Start DataOps bot

# ── Tracing ──
make jaeger-up         # Start Jaeger UI
make otel-demo         # Demo distributed trace
```

---

## 🚨 Troubleshooting

<details>
<summary><b>Airflow won't start</b></summary>

```bash
docker compose logs airflow-init
docker compose logs airflow-webserver

# Full reset:
docker compose down -v
docker compose up -d
```
</details>

<details>
<summary><b>dbt connection failed</b></summary>

```bash
docker compose exec dbt dbt debug
```

Verify `profiles.yml` → `host: postgres` (Docker service name).
</details>

<details>
<summary><b>Marquez UI is empty</b></summary>

OpenLineage events require Airflow to trigger a DAG:
```bash
make pipeline    # Then refresh Marquez UI
```
</details>

<details>
<summary><b>Debezium connector fails</b></summary>

```bash
make debezium-status    # Check connector state
make debezium-restart   # Restart connector task
```

Ensure MySQL has `binlog-format=ROW` and GTID enabled.
</details>

<details>
<summary><b>Kafka consumer lag</b></summary>

```bash
make cdc-topics         # Check topic list
docker compose logs kafka
```

The CDC lag exporter exposes metrics at http://localhost:9188/metrics.
</details>

<details>
<summary><b>Port conflict</b></summary>

Edit `docker-compose.yml`, change the **left** port in any mapping:
```yaml
ports:
  - "NEW_PORT:8080"  # Change left side only
```
</details>

---

## 📚 Documentation

| Document | Description |
|----------|-------------|
| [HUONG_DAN_HOC_PROJECT.md](./HUONG_DAN_HOC_PROJECT.md) | Learning guide for freshers (~14K words) |
| [HUONG_DAN_CHAY_PROJECT.md](./HUONG_DAN_CHAY_PROJECT.md) | Step-by-step execution guide |
| [HUONG_DAN_FILE_BY_FILE.md](./HUONG_DAN_FILE_BY_FILE.md) | File-by-file code walkthrough |
| [SETUP_NEW_FEATURES.md](./SETUP_NEW_FEATURES.md) | New features setup guide |
| [docs/DEMO.md](./docs/DEMO.md) | Demo scenarios walkthrough |
| [docs/RUNTIME_NOTES.md](./docs/RUNTIME_NOTES.md) | Real-world issues & fixes |
| [contracts/README.md](./contracts/README.md) | Data contracts documentation |
| [governance/FLOW.md](./governance/FLOW.md) | Governance implementation flow |

---

## 📝 License

MIT — Free to use, learn, and customize.

---

## 🙌 Credits

Built as a learning & portfolio project for Data Engineers.

Inspired by:
- [Monte Carlo](https://www.montecarlodata.com/), [Bigeye](https://www.bigeye.com/), [Anomalo](https://www.anomalo.com/) — Commercial data observability
- [OpenLineage](https://openlineage.io/) + [Marquez](https://marquezproject.github.io/marquez/) — Open source lineage
- Andreas Kretz, Marc Lamberti, Joe Reis — Data engineering community

---

**Questions?** Open an [issue](https://github.com/gia-baonguyen/shopvn-data-observability/issues) or check the [learning guide](./HUONG_DAN_HOC_PROJECT.md).
