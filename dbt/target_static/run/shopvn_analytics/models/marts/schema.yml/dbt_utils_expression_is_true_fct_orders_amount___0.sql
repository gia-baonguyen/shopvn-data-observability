select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      



select
    1
from "warehouse"."marts_marts"."fct_orders"

where not(amount > 0)


      
    ) dbt_internal_test