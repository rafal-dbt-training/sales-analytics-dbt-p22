select o.order_id, o.customer_id, o.order_date, d.region, o.order_amount
from {{ ref('stg_orders') }} o
join {{ ref('dim_customer') }} d on d.customer_id = o.customer_id
where o.order_status in ('COMPLETE', 'CANCELLED')
  and o.order_amount >= 0
