
  
    

  create  table "warehouse"."marts_marts"."fct_orders__dbt_tmp"
  
  
    as
  
  (
    -- ============================================================
-- Model: fct_orders
-- Layer: marts (gold)
-- Purpose: Fact table chính cho phân tích
-- ============================================================



WITH orders AS (
    SELECT * FROM "warehouse"."marts_staging"."stg_orders"
),

users AS (
    SELECT user_id, country, tier FROM "warehouse"."marts_staging"."stg_users"
),

products AS (
    SELECT product_id, category, price AS unit_price FROM "warehouse"."marts_staging"."stg_products"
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
    CASE
        WHEN o.status IN ('delivered', 'shipped', 'paid') THEN TRUE
        ELSE FALSE
    END                                       AS is_successful,
    CASE
        WHEN o.status = 'cancelled' THEN TRUE
        ELSE FALSE
    END                                       AS is_cancelled
FROM orders o
LEFT JOIN users u    ON o.user_id = u.user_id
LEFT JOIN products p ON o.product_id = p.product_id
  );
  