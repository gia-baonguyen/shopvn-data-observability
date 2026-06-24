select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      



select
    1
from "warehouse"."marts_marts"."dim_users"

where not(lifetime_value >= 0)


      
    ) dbt_internal_test