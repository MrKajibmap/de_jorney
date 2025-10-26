# loaders/load_dds_fact_sales_from_snapshots.py
from datetime import datetime, timezone
from typing import Optional
from _utils import get_conn

SQL_GET_LATEST_BATCH = "SELECT max(batch_dttm) FROM stage.orders_snapshots;"

SQL_INSERT_NEW = """
INSERT INTO dds.fact_sales (order_id, order_ts, customer_sk, amount)
SELECT
  s.order_id,
  s.order_ts,
  dds.f_customer_sk_at(s.customer_id, s.order_ts) AS customer_sk,
  s.amount
FROM stage.orders_snapshots s
LEFT JOIN dds.fact_sales f ON f.order_id = s.order_id
WHERE s.batch_dttm = %s
  AND f.order_id IS NULL;
"""

# Обновляем, если изменилась сумма/время или PIT-резолюция customer_sk
SQL_UPDATE_CHANGED = """
UPDATE dds.fact_sales f
SET amount      = s.amount,
    order_ts    = s.order_ts,
    customer_sk = dds.f_customer_sk_at(s.customer_id, s.order_ts)
FROM stage.orders_snapshots s
WHERE s.batch_dttm = %s
  AND s.order_id = f.order_id
  AND (
        f.amount   IS DISTINCT FROM s.amount
     OR f.order_ts IS DISTINCT FROM s.order_ts
     OR f.customer_sk IS DISTINCT FROM dds.f_customer_sk_at(s.customer_id, s.order_ts)
  );
"""

def _resolve_batch(cur, batch_iso: Optional[str]) -> datetime:
    """Определяем целевой batch_dttm: из параметра или берём последний из снапшотов."""
    if batch_iso:
        # поддержка 'Z'
        if batch_iso.endswith("Z"):
            batch_iso = batch_iso[:-1] + "+00:00"
        return datetime.fromisoformat(batch_iso)
    cur.execute(SQL_GET_LATEST_BATCH)
    val = cur.fetchone()[0]
    if val is None:
        raise RuntimeError("В stage.orders_snapshots нет ни одного среза (max(batch_dttm) = NULL).")
    return val

def run(batch_iso: Optional[str] = None):
    ins = upd = 0
    with get_conn("dwh") as conn, conn.cursor() as cur:
        batch_dttm = _resolve_batch(cur, batch_iso)

        # вставка новых заказов из выбранного среза
        cur.execute(SQL_INSERT_NEW, (batch_dttm,))
        ins = cur.rowcount or 0
        print(f"[INFO]: Insert operations completed.")
        # обновление существующих заказов по данным выбранного среза
        cur.execute(SQL_UPDATE_CHANGED, (batch_dttm,))
        upd = cur.rowcount or 0

    print(f"[fact_sales ⟵ snapshots] batch={batch_dttm.isoformat()} inserted={ins} updated={upd}")

if __name__ == "__main__":
    import sys
    # Usage:
    #   python loaders/load_dds_fact_sales_from_snapshots.py
    #   python loaders/load_dds_fact_sales_from_snapshots.py 2025-10-26T12:00:00Z
    arg = sys.argv[1] if len(sys.argv) > 1 else None
    run(arg)
