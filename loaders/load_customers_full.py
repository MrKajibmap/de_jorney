# loaders/load_customers_full.py
from psycopg2.extras import execute_values
from _utils import get_conn

BATCH_SIZE = 5000

def fetch_source_batches(batch_size=BATCH_SIZE):
    """Читаем из source.public.customers батчами."""
    with get_conn("src") as conn, conn.cursor() as cur:
        cur.itersize = batch_size
        cur.execute("""
            SELECT customer_id, first_name, last_name, email
            FROM public.customers
            ORDER BY customer_id
        """)
        while True:
            rows = cur.fetchmany(batch_size)
            if not rows:
                break
            yield rows

def full_refresh():
    """TRUNCATE + вставка всего набора в dwh.stage.customers."""
    total = 0
    with get_conn("dwh") as conn, conn.cursor() as cur:
        # чистим при каждом полном обновлении
        cur.execute("TRUNCATE TABLE stage.customers")
        for rows in fetch_source_batches():
            execute_values(
                cur,
                """
                INSERT INTO stage.customers (customer_id, first_name, last_name, email)
                VALUES %s
                """,
                rows,
                page_size=1000,
            )
            total += len(rows)
        # with-коммит подтвердит транзакцию, если исключений не было
    print(f"Full refresh done. Loaded rows: {total}")

if __name__ == "__main__":
    full_refresh()
