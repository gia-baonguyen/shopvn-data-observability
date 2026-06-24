-- ============================================================
-- Model: stg_products
-- Layer: staging (silver)
-- ============================================================

{{ config(materialized='view') }}

WITH source AS (
    SELECT * FROM {{ source('raw', 'raw_products') }}
)

SELECT
    product_id,
    TRIM(name)           AS product_name,
    LOWER(category)      AS category,
    price,
    stock,
    created_at,
    ingested_at
FROM source
WHERE price > 0
