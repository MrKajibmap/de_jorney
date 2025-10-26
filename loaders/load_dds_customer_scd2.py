# loaders/load_dds_customer_scd2.py
from datetime import datetime, timezone
from _utils import get_conn

# Выражение хэша бизнес-атрибутов (ссылаться как {HASH_EXPR} c alias s.*)
HASH_EXPR = """
md5(
  coalesce(s.customer_id::text,'') || '|' ||
  coalesce(s.first_name,'') || '|' ||
  coalesce(s.last_name,'')  || '|' ||
  coalesce(s.email,'')
)
"""

SQL_CLOSE_CHANGED = f"""
/* Закрываем текущие версии, где атрибуты изменились */
WITH changed AS (
  SELECT d.customer_sk
  FROM dds.dim_customer_scd2 d
  JOIN stage.customers s
    ON s.customer_id = d.customer_id
  WHERE d.is_current
    AND d.src_hash IS DISTINCT FROM {HASH_EXPR}
)
UPDATE dds.dim_customer_scd2 d
SET valid_to_dttm = %s,       -- <-- as_of
    is_current    = false
FROM changed c
WHERE d.customer_sk = c.customer_sk;
"""

SQL_INSERT_NEW_AND_CHANGED = f"""
/* Вставляем новые версии (новые ключи и изменившиеся) */
INSERT INTO dds.dim_customer_scd2
  (customer_id, first_name, last_name, email, src_hash,
   valid_from_dttm, valid_to_dttm, is_current)
SELECT
  s.customer_id, s.first_name, s.last_name, s.email,
  {HASH_EXPR} AS src_hash,
  %s AS valid_from_dttm,      -- <-- as_of
  NULL::timestamp,
  TRUE AS is_current
FROM stage.customers s
LEFT JOIN dds.dim_customer_scd2 d
  ON d.customer_id = s.customer_id AND d.is_current
WHERE d.customer_id IS NULL                       -- новый ключ
   OR d.src_hash IS DISTINCT FROM {HASH_EXPR};    -- изменились атрибуты
"""

def run():
    """
    Выполняет SCD2-обновление:
      1) фиксируем as_of = один UTC timestamp на всю транзакцию;
      2) закрываем изменившиеся текущие версии (valid_to = as_of);
      3) вставляем новые версии с valid_from = as_of (для новых/изменившихся);
    """
    as_of = datetime.now(timezone.utc)  # одна метка времени на пару close/insert

    closed = inserted = 0
    with get_conn("dwh") as conn, conn.cursor() as cur:
        # 1) закрыть версии, где хэш атрибутов изменился
        cur.execute(SQL_CLOSE_CHANGED, (as_of,))
        closed = cur.rowcount or 0

        # 2) вставить новые актуальные версии (новые и изменившиеся)
        cur.execute(SQL_INSERT_NEW_AND_CHANGED, (as_of,))
        inserted = cur.rowcount or 0

        # транзакция закроется автоматически:
        # - без исключений: COMMIT
        # - при исключении: ROLLBACK

    print(f"[dds scd2] as_of={as_of.isoformat()}  closed={closed}  inserted={inserted}")

if __name__ == "__main__":
    run()
