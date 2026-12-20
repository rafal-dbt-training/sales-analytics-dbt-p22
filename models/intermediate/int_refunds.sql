-- Decide which events qualify, what a row means, and how to join safely.
-- Expose order_id and a numeric refunded column. Use source().
select order_id, sum(amount) as refunded
from {{ source('sales_raw','raw_refunds') }}
where status = 'APPROVED'
group by order_id
