-- stage.customers определение

-- Drop table

-- DROP TABLE stage.customers;

CREATE TABLE stage.customers (
	customer_id int4 NOT NULL,
	first_name varchar(50) NULL,
	last_name varchar(50) NULL,
	email varchar(100) NULL,
	CONSTRAINT customers_pkey PRIMARY KEY (customer_id)
);




-- схема DDS
CREATE SCHEMA IF NOT EXISTS dds;


-- таблица SCD2
CREATE TABLE IF NOT EXISTS dds.dim_customer_scd2 (
  customer_sk      BIGSERIAL PRIMARY KEY,     -- суррогатный ключ
  customer_id      INT NOT NULL,              -- бизнес-ключ
  first_name       VARCHAR(50),
  last_name        VARCHAR(50),
  email            VARCHAR(100),
  src_hash         TEXT NOT NULL,             -- контроль изменения атрибутов
  valid_from_dttm  TIMESTAMP NOT NULL,
  valid_to_dttm    TIMESTAMP,
  is_current       BOOLEAN NOT NULL DEFAULT TRUE
);

-- одна текущая версия на бизнес-ключ
CREATE UNIQUE INDEX IF NOT EXISTS ux_dim_customer_scd2_current
  ON dds.dim_customer_scd2 (customer_id)
  WHERE is_current;

-- удобный индекс по истории
CREATE INDEX IF NOT EXISTS ix_dim_customer_scd2_hist
  ON dds.dim_customer_scd2 (customer_id, valid_from_dttm DESC);


CREATE TABLE IF NOT EXISTS stage.orders_snapshots (
  order_id     BIGINT        NOT NULL,
  order_ts     timestamptz   NOT NULL,
  customer_id  INT           NOT NULL,
  amount       NUMERIC(12,2) NOT NULL CHECK (amount >= 0),
  batch_dttm   timestamptz   NOT NULL,           -- метка среза (одна для всего батча)
  CONSTRAINT pk_orders_snap PRIMARY KEY (order_id, batch_dttm)
);

-- (опционально) быстрый доступ к последнему срезу
CREATE MATERIALIZED VIEW IF NOT EXISTS stage.v_latest_orders AS
SELECT o.*
FROM stage.orders_snapshots o
JOIN (
  SELECT max(batch_dttm) AS last_batch FROM stage.orders_snapshots
) x ON o.batch_dttm = x.last_batch
WITH NO DATA;  -- наполни через REFRESH


CREATE TABLE IF NOT EXISTS dds.fact_sales (
  sales_id    bigserial PRIMARY KEY,
  order_id    bigint NOT NULL,
  order_ts    timestamptz NOT NULL,
  customer_sk bigint NOT NULL,
  amount      numeric(12,2) NOT NULL,
  CONSTRAINT fk_fact_customer FOREIGN KEY (customer_sk)
    REFERENCES dds.dim_customer_scd2(customer_sk)
);

CREATE UNIQUE INDEX IF NOT EXISTS ux_fact_sales_order ON dds.fact_sales(order_id);
CREATE INDEX IF NOT EXISTS ix_fact_sales_ts ON dds.fact_sales(order_ts);
CREATE INDEX IF NOT EXISTS ix_fact_sales_cust ON dds.fact_sales(customer_sk);
