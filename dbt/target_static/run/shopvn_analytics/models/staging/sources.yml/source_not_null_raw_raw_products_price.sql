select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
    



select price
from "warehouse"."raw"."raw_products"
where price is null



      
    ) dbt_internal_test