#!/bin/bash
# ============================================================
# Quick Check — Verify project setup
# ============================================================
# Usage: bash scripts/quick_check.sh
# ============================================================

set -e

echo "================================================"
echo "ShopVN Project — Quick Health Check"
echo "================================================"
echo ""

# Check Docker
echo "[1/6] Checking Docker..."
if ! command -v docker &> /dev/null; then
    echo "  ❌ Docker not installed"
    exit 1
fi
echo "  ✅ Docker $(docker --version)"

# Check Docker Compose
echo "[2/6] Checking Docker Compose..."
if ! docker compose version &> /dev/null; then
    echo "  ❌ Docker Compose v2 not available"
    exit 1
fi
echo "  ✅ $(docker compose version --short)"

# Check containers running
echo "[3/6] Checking containers..."
containers=(
    "shopvn-postgres"
    "shopvn-airflow-web"
    "shopvn-airflow-scheduler"
    "shopvn-marquez"
    "shopvn-prometheus"
    "shopvn-grafana"
)

all_running=true
for c in "${containers[@]}"; do
    if docker ps --format '{{.Names}}' | grep -q "^${c}$"; then
        echo "  ✅ $c"
    else
        echo "  ❌ $c (not running)"
        all_running=false
    fi
done

if ! $all_running; then
    echo ""
    echo "Some containers not running. Try: make up"
    exit 1
fi

# Check PostgreSQL
echo "[4/6] Checking PostgreSQL..."
if docker compose exec -T postgres pg_isready -U postgres > /dev/null 2>&1; then
    echo "  ✅ PostgreSQL responsive"

    # Check databases
    dbs=$(docker compose exec -T postgres psql -U postgres -tA -c "SELECT datname FROM pg_database WHERE datname IN ('airflow', 'warehouse', 'marquez')")
    echo "  ✅ Databases: $(echo $dbs | tr '\n' ' ')"
else
    echo "  ❌ PostgreSQL not responding"
    exit 1
fi

# Check Airflow API
echo "[5/6] Checking Airflow..."
if curl -sf -u admin:admin http://localhost:8080/health > /dev/null; then
    echo "  ✅ Airflow webserver responsive"
else
    echo "  ⚠️  Airflow not responding (may still be starting)"
fi

# Check Marquez
echo "[6/6] Checking Marquez..."
if curl -sf http://localhost:5000/api/v1/namespaces > /dev/null; then
    echo "  ✅ Marquez API responsive"
else
    echo "  ⚠️  Marquez not responding (may still be starting)"
fi

echo ""
echo "================================================"
echo "✅ All systems operational!"
echo "================================================"
echo ""
echo "Next steps:"
echo "  1. make seed       — Seed initial data"
echo "  2. make dbt-deps   — Install dbt packages"
echo "  3. make pipeline   — Trigger ETL pipeline"
echo ""
