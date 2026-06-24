# Demo Scenarios

> 5 kịch bản demo để show project hoạt động ra sao.

---

## Demo 1: Happy Path — Pipeline Thành Công

**Mục đích**: Show pipeline E2E hoạt động.

### Steps

```bash
# 1. Start stack
make up

# 2. Wait ~60s, then check status
make ps

# 3. Seed initial data
make seed

# 4. Install dbt packages
make dbt-deps

# 5. Run pipeline
make pipeline
```

### Verify

- **Airflow UI** (http://localhost:8080): DAG `etl_daily_orders` → all tasks ✅
- **Marquez UI** (http://localhost:3000): Graph hiển thị lineage raw → staging → marts
- **PostgreSQL**: Check data tồn tại
  ```sql
  -- Connect: psql -h localhost -U postgres -d warehouse
  SELECT COUNT(*) FROM marts.mart_revenue_daily;
  SELECT * FROM marts.mart_revenue_daily ORDER BY order_date DESC LIMIT 10;
  ```
- **Grafana** (http://localhost:3030): Dashboard "Data Health Overview" có data

---

## Demo 2: Silent Failure Detection

**Mục đích**: Show project bắt được lỗi mà server monitoring không thấy.

### Inject lỗi

```bash
# Drop 30% rows (severe)
docker compose exec postgres psql -U postgres -d warehouse -c "
    DELETE FROM raw.raw_orders WHERE ctid IN (
        SELECT ctid FROM raw.raw_orders ORDER BY RANDOM() LIMIT 5000
    );
"
```

### Trigger pipeline

```bash
make pipeline
```

### Quan sát

- **Airflow**: Task `dbt_test_staging` sẽ FAIL (row count test)
- **Great Expectations**: `expect_table_row_count_to_be_between` FAIL
- **Logs**: Chi tiết violation

**Insight**: Server monitoring (CPU, RAM) hoàn toàn normal — nhưng quality check bắt được!

---

## Demo 3: Schema Drift

**Mục đích**: Show bắt được khi schema thay đổi.

### Inject

```bash
make chaos-drift
```

### Trigger

```bash
make pipeline
```

### Quan sát

- **Great Expectations**: Cảnh báo có cột mới `new_mystery_field`
- **dbt sources**: Test fail nếu schema lock được enable
- **Marquez UI**: Hiển thị schema change trong dataset facet

### Recovery

```bash
docker compose exec postgres psql -U postgres -d warehouse -c "
    ALTER TABLE raw.raw_orders DROP COLUMN IF EXISTS new_mystery_field;
"
```

---

## Demo 4: Semantic Drift

**Mục đích**: Show bắt giá trị enum mới (đây là lỗi rất khó detect bằng cách thông thường).

### Inject

```bash
make chaos-semantic
```

Script này UPDATE 50 rows orders với status = `'partial_refund'` (không nằm trong accepted list).

### Trigger

```bash
make pipeline
```

### Quan sát

- **dbt test `accepted_values`** FAIL trên cột `status`
- **Great Expectations** `expect_column_values_to_be_in_set` FAIL
- Alert được fire

### Recovery

```bash
docker compose exec postgres psql -U postgres -d warehouse -c "
    UPDATE raw.raw_orders SET status = 'cancelled' WHERE status = 'partial_refund';
"
```

---

## Demo 5: Lineage-Based Impact Analysis

**Mục đích**: Show power của lineage khi debug.

### Scenario
Sếp nói: "Số liệu doanh thu hôm nay sai!"

### Workflow

1. **Mở Grafana** → xem `mart_revenue_daily` → confirm số sai

2. **Mở Marquez** → tìm dataset `mart_revenue_daily`

3. **Click vào graph** → trace ngược upstream:
   ```
   mart_revenue_daily ← fct_orders ← stg_orders ← raw.raw_orders
   ```

4. **Check từng dataset** xem quality score, last run

5. **Phát hiện** root cause ở dataset sai

6. **Trace xuôi** từ root cause: xem những gì sẽ bị ảnh hưởng

---

## Demo 6: MTTD Measurement

**Mục đích**: Measure Mean Time To Detect.

### Script

```bash
# Inject lỗi tại T=0
echo "Inject time: $(date +%H:%M:%S)"
make chaos-null

# Run pipeline (mỗi 15 phút)
sleep 60  # giả sử pipeline chạy mỗi phút
make pipeline

# Check khi alert đầu tiên fire
echo "Detection time: ..."
```

### Expected result

| Scenario | MTTD (với observability) | MTTD (không có) |
|----------|--------------------------|-----------------|
| NULL injection | 1-2 phút | Hàng giờ/ngày |
| Row drop | 1-2 phút | Hàng giờ/ngày |
| Schema drift | 1-2 phút | Tuần (khi pipeline crash) |
| Semantic drift | 1-2 phút | Không bao giờ (silent) |

---

## Demo Video Script (5 phút)

```
0:00  Intro: "Đây là ShopVN — data platform với observability"
0:30  Tour kiến trúc qua diagram
1:00  Show Airflow UI — pipeline running
1:30  Show Marquez — lineage graph
2:00  Inject chaos: drop rows
2:30  Pipeline re-run → quality fail
3:00  Show alert trong logs
3:30  Marquez trace root cause
4:00  Fix → recovery
4:30  Closing: "MTTD < 1 phút, không cần CEO báo"
```
