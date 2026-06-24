
  create view "warehouse"."marts_staging"."stg_products__dbt_tmp"
    
    
  as (
    -- ============================================================
-- Model: stg_products
-- Layer: staging (silver)
-- ============================================================



WITH source AS (
    SELECT * FROM "warehouse"."raw"."raw_products"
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
  );