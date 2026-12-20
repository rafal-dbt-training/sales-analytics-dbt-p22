-- Write the query. Use ref for every model dependency.
-- Output in this order: order_month (date), region, paid, refunded, net
-- Decide which date defines the reporting period and how to keep zero results.
select date_trunc('month', f.order_date)::date as order_month, f.region,
       sum(coalesce(p.paid,0)) as paid,
       sum(coalesce(r.refunded,0)) as refunded,
       sum(coalesce(p.paid,0) - coalesce(r.refunded,0)) as net
from {{ ref('fct_order') }} f
left join {{ ref('int_payments') }} p on p.order_id = f.order_id
left join {{ ref('int_refunds') }} r on r.order_id = f.order_id
group by 1, 2
