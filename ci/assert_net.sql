EXECUTE IMMEDIATE $$
DECLARE
  mismatch EXCEPTION (-20002, 'Monthly refund KPI mismatch');
  bad_rows NUMBER;
BEGIN
  WITH deltas (order_month, region, paid, refunded, net, delta_n) AS (
    SELECT DATE '2026-10-01', 'NORTH', 230, 30, 200, -1
    UNION ALL
    SELECT DATE '2026-10-01', 'SOUTH', 50, 50, 0, -1
    UNION ALL
    SELECT order_month, region, paid, refunded, net, 1
    FROM MART_NET_BY_REGION
  ), differences AS (
    SELECT order_month, region, paid, refunded, net
    FROM deltas
    GROUP BY order_month, region, paid, refunded, net
    HAVING SUM(delta_n) <> 0
  )
  SELECT COUNT(*) INTO :bad_rows FROM differences;
  IF (bad_rows <> 0) THEN
    RAISE mismatch;
  END IF;
  RETURN 'NET KPI PASS';
END;
$$;
