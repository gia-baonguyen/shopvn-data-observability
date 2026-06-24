
  create view "warehouse"."marts_staging"."stg_users__dbt_tmp"
    
    
  as (
    -- ============================================================
-- Model: stg_users
-- Layer: staging (silver)
-- Purpose: Clean + standardize bảng users
-- ============================================================



WITH source AS (
    SELECT * FROM "warehouse"."raw"."raw_users"
),

cleaned AS (
    SELECT
        user_id,
        LOWER(TRIM(email))      AS email,
        TRIM(full_name)         AS full_name,
        phone,
        UPPER(country)          AS country,
        LOWER(tier)             AS tier,
        created_at,
        ingested_at
    FROM source
    -- Loại email không hợp lệ
    WHERE email IS NOT NULL
      AND email LIKE '%@%'
)

SELECT * FROM cleaned
  );