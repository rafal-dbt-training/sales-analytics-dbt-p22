select count(*) as n, sum(order_amount) as sales
from {{ ref('fct_order') }}
having count(*) <> 4 or coalesce(sum(order_amount),0) <> 280
