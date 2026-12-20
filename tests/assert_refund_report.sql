with observed as (
  select count(*) as n,
    sum(case when order_month = '2026-10-01' and region='NORTH' and paid=230 and refunded=30 and net=200 then 1 else 0 end) as north_ok,
    sum(case when order_month = '2026-10-01' and region='SOUTH' and paid=50 and refunded=50 and net=0 then 1 else 0 end) as south_ok
  from {{ ref('mart_net_by_region') }}
)
select * from observed
where n <> 2 or north_ok <> 1 or south_ok <> 1
