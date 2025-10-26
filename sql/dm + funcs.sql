CREATE OR REPLACE VIEW dds.v_customer_current AS
SELECT
  customer_sk,
  customer_id,
  first_name,
  last_name,
  email,
  src_hash,
  valid_from_dttm,
  valid_to_dttm,
  is_current
FROM dds.dim_customer_scd2
WHERE is_current;


--Когда грузим факты, нам нужно найти актуальную на момент события версию dimension. Делаем безопасную функцию:
CREATE OR REPLACE FUNCTION dds.f_customer_sk_at(p_customer_id int, p_as_of timestamptz)
RETURNS bigint LANGUAGE sql STABLE AS $$
  SELECT customer_sk
  FROM dds.dim_customer_scd2
  WHERE customer_id = p_customer_id
    AND valid_from_dttm <= p_as_of
    AND (valid_to_dttm  IS NULL OR p_as_of < valid_to_dttm)
  ORDER BY valid_from_dttm DESC
  LIMIT 1;
$$;

--
--Пример: как использовать PIT при загрузке факта
--Предположим, есть снапшот заказов в stage.orders(order_id, order_ts, customer_id, ...). Грузим факт и резолвим customer_sk на момент order_ts:
--INSERT INTO dds.fact_sales (order_id, order_ts, customer_sk, ... )
--SELECT
--  o.order_id,
--  o.order_ts,
--  dds.f_customer_sk_at(o.customer_id, o.order_ts) AS customer_sk,
--  ...
--FROM stage.orders o;

--Индекс для ускорения PIT-джойна:
--CREATE INDEX IF NOT EXISTS ix_dim_customer_scd2_pit
--ON dds.dim_customer_scd2 (customer_id, valid_from_dttm DESC, valid_to_dttm);


