select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
    

with all_values as (

    select
        lifecycle_stage as value_field,
        count(*) as n_records

    from "warehouse"."marts_marts"."dim_users"
    group by lifecycle_stage

)

select *
from all_values
where value_field not in (
    'never_purchased','active','at_risk','churned'
)



      
    ) dbt_internal_test