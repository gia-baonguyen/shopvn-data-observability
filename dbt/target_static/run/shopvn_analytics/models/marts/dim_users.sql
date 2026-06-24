
  
    

  create  table "warehouse"."marts_marts"."dim_users__dbt_tmp"
  
  
    as
  
  (
    -- ============================================================
-- Model: dim_users
-- Layer: marts (gold)
-- Purpose: Dimension table với enriched fields
-- ============================================================



WITH users AS (
    SELECT * FROM "warehouse"."marts_staging"."stg_users"
),

user_stats AS (
    SELECT
        user_id,
        COUNT(*)                                          AS total_orders,
        SUM(amount)                                       AS lifetime_value,
        SUM(amount) FILTER (WHERE status IN ('delivered', 'shipped')) AS completed_value,
        MAX(created_at)                                   AS last_order_at,
        MIN(created_at)                                   AS first_order_at
    FROM "warehouse"."marts_staging"."stg_orders"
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
  );
  