
    
    

with all_values as (

    select
        tier as value_field,
        count(*) as n_records

    from "warehouse"."marts_staging"."stg_users"
    group by tier

)

select *
from all_values
where value_field not in (
    'bronze','silver','gold','platinum'
)


