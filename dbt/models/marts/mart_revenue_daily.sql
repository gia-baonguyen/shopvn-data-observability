-- ============================================================
-- Model: mart_revenue_daily
-- Layer: marts (gold) — READY FOR DASHBOARD
-- Purpose: Doanh thu theo ngày × country × tier
-- ============================================================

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
