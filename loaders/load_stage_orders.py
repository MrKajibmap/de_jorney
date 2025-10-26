# loaders/load_stage_orders_from_src.py
import sys
from datetime import datetime, timezone
from typing import Optional
from psycopg2.extras import execute_values
from _utils import get_conn

SRC_BATCH = 50000   # сколько строк читаем за раз из source
PAGE_SIZE = 2000    # сколько строк шьём в один INSERT в DWH

SQL_FULL = """
    SELECT v.order_id, v.order_ts, v.customer_id, v.amount
    FROM public.v_order_amounts v
    ORDER BY v.order_id
"""

SQL_INCR = """
    SELECT v.order_id, v.order_ts, v.customer_id, v.amount
    FROM public.v_order_amounts v
    JOIN public.orders o USING (order_id)
    WHERE o.updated_at >= %s
    ORDER BY v.order_id
"""

UPSERT_SQL = """
    INSERT INTO stage.orders (order_id, order_ts, customer_id, amount, batch_dttm)
    VALUES %s
    ON CONFLICT (order_id) DO UPDATE SET
        order_ts    = EXCLUDED.order_ts,
        customer_id = EXCLUDED.customer_id,
        amount      = EXCLUDED.amount,
        batch_dttm  = EXCLUDED.batch_dttm
    RETURNING (xmax = 0)::int AS inserted,
              (xmax <> 0)::int AS updated;
"""

def stream_source_rows(since: Optional[str] = None):
    """
    Стримим строки из source:
      - full: всё из public.v_order_amounts
      - incr: только где orders.updated_at >= :since
    """
    with get_conn("src") as conn:
        with conn.cursor(name="orders_stream") as cur:  # server-side cursor
            cur.itersize = SRC_BATCH
            if since:
                cur.execute(SQL_INCR, (since,))
            else:
                cur.execute(SQL_FULL)
            while True:
                rows = cur.fetchmany(SRC_BATCH)
                if not rows:
                    break
                yield rows

def load_stage_orders_from_src(since: Optional[str] = None):
    """
    Кладём в DWH/stage.orders с UPSERT и единой меткой батча (UTC).
    :param since: ISO-время (например, '2025-10-25T00:00:00Z') для инкрементальной загрузки;
                  если None — full загрузка.
    """
    as_of = datetime.now(timezone.utc)
    total_in = total_ins = total_upd = 0

    with get_conn("dwh") as dwh, dwh.cursor() as cur_dwh:
        for chunk in stream_source_rows(since):
            total_in += len(chunk)
            payload = [(o_id, o_ts, c_id, amt, as_of) for (o_id, o_ts, c_id, amt) in chunk]
            ret = execute_values(cur_dwh, UPSERT_SQL, payload, page_size=PAGE_SIZE, fetch=True)
            if ret:
                total_ins += sum(r[0] for r in ret)
                total_upd += sum(r[1] for r in ret)

    mode = f"incr since={since}" if since else "full"
    print(f"[stage.orders←source] mode={mode} as_of={as_of.isoformat()} "
          f"read={total_in} inserted≈{total_ins} updated≈{total_upd}")

if __name__ == "__main__":
    # Usage:
    #   python loaders/load_stage_orders_from_src.py            # full
    #   python loaders/load_stage_orders_from_src.py 2025-10-25T00:00:00Z   # incr
    since_arg = sys.argv[1] if len(sys.argv) > 1 else None
    load_stage_orders_from_src(since_arg)
