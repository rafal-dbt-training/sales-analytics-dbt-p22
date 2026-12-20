-- Decide which events qualify, what a row means, and how to join safely.
-- Expose order_id and a numeric paid column. Use source().
select order_id, sum(amount) as paid
from {{ source('sales_raw','raw_payments') }}
where status = 'SUCCESS'
group by order_id
