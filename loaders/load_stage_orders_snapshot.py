# loaders/load_stage_orders_snapshot.py
import sys
from datetime import datetime, timezone
from typing import Optional
from psycopg2.extras import execute_values
from _utils import get_conn

SRC_BATCH = 50000
PAGE_SIZE = 2000

SQL_SRC_ALL = """
    SELECT order_id, order_ts, customer_id, amount
    FROM public.v_order_amounts
    ORDER BY order_id
"""

def stream_source_all():
    with get_conn("src") as conn:
        with conn.cursor(name="orders_snapshot_stream") as cur:
            cur.itersize = SRC_BATCH
            cur.execute(SQL_SRC_ALL)
            while True:
                rows = cur.fetchmany(SRC_BATCH)
                if not rows:
                    break
                yield rows

UPSERT_SNAPSHOT = """
    INSERT INTO stage.orders_snapshots
      (order_id, order_ts, customer_id, amount, batch_dttm)
    VALUES %s
    ON CONFLICT (order_id, batch_dttm) DO NOTHING
"""

def load_snapshot(batch_iso: Optional[str] = None):
    """
    Делает append-only срез в stage.orders_snapshots.
    :param batch_iso: фиксированная метка батча в ISO (e.g. '2025-10-26T12:00:00Z').
                      Если не задано — возьмём текущее время (UTC).
    """
    batch_dttm = (
        datetime.fromisoformat(batch_iso.replace("Z", "+00:00"))
        if batch_iso else datetime.now(timezone.utc)
    )

    total_in = total_ins = 0
    with get_conn("dwh") as dwh, dwh.cursor() as cur:
        for chunk in stream_source_all():
            total_in += len(chunk)
            payload = [(o, ts, cid, amt, batch_dttm) for (o, ts, cid, amt) in chunk]
            execute_values(cur, UPSERT_SNAPSHOT, payload, page_size=PAGE_SIZE, fetch=False)
            # оценим вставки как размер чанка минус «конфликты» (точно считать дорого;
            # если важно — можно RETURNING и sum, но это замедлит вставку)
            total_ins += len(chunk)

    print(f"[stage.orders_snapshots] batch={batch_dttm.isoformat()} "
          f"read={total_in} inserted≤{total_ins} (ON CONFLICT DO NOTHING)")

if __name__ == "__main__":
    # Usage:
    #   python loaders/load_stage_orders_snapshot.py
    #   python loaders/load_stage_orders_snapshot.py 2025-10-26T12:00:00Z
    arg = sys.argv[1] if len(sys.argv) > 1 else None
    load_snapshot(arg)
