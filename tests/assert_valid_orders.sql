select f.order_id, f.order_amount, s.order_status
from {{ ref('fct_order') }} f
left join {{ ref('stg_orders') }} s on s.order_id=f.order_id
left join {{ ref('dim_customer') }} d on d.customer_id=f.customer_id
where s.order_id is null or s.order_status is null or s.order_status <> 'COMPLETE'
   or d.customer_id is null or s.customer_id is null or f.customer_id is null
   or s.customer_id <> f.customer_id
   or f.order_amount is null or f.order_amount < 0
