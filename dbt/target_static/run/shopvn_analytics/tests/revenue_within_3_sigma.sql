select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      -- ============================================================
-- Custom test: Doanh thu ngày không lệch quá 3 sigma so với baseline
-- ============================================================
-- Phát hiện anomaly đơn giản bằng z-score.
-- Test FAIL = trả về rows (rows = vi phạm).
-- ============================================================

WITH daily_revenue AS (
    SELECT
        order_date,
        SUM(revenue) AS day_revenue
    FROM "warehouse"."marts_marts"."mart_revenue_daily"
    GROUP BY order_date
),

stats AS (
    SELECT
        AVG(day_revenue) AS mean_rev,
        STDDEV(day_revenue) AS std_rev
    FROM daily_revenue
    WHERE order_date < CURRENT_DATE - INTERVAL '1 day'  -- baseline = trừ hôm qua
),

today AS (
    SELECT day_revenue
    FROM daily_revenue
    WHERE order_date = CURRENT_DATE - INTERVAL '1 day'
)

-- Trả rows nếu z-score > 3 (anomaly)
SELECT
    t.day_revenue,
    s.mean_rev,
    s.std_rev,
    ABS(t.day_revenue - s.mean_rev) / NULLIF(s.std_rev, 0) AS z_score
FROM today t
CROSS JOIN stats s
WHERE s.std_rev > 0
  AND ABS(t.day_revenue - s.mean_rev) / s.std_rev > 3
      
    ) dbt_internal_test