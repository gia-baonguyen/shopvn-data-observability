
    
    

with all_values as (

    select
        status as value_field,
        count(*) as n_records

    from "warehouse"."marts_staging"."stg_orders"
    group by status

)

select *
from all_values
where value_field not in (
    'pending','paid','shipped','delivered','cancelled'
)


