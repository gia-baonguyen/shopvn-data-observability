-- ============================================================
-- Model: stg_orders
-- Layer: staging (silver)
-- Purpose: Clean orders + filter test data
-- ============================================================

{{ config(materialized='view') }}

WITH source AS (
    SELECT * FROM {{ source('raw', 'raw_orders') }}
)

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
FROM source
WHERE amount > 0                     -- loại đơn negative (data lỗi)
  AND user_id IS NOT NULL
  AND product_id IS NOT NULL
