



select
    1
from "warehouse"."marts_marts"."dim_users"

where not(lifetime_value >= 0)

