# loaders/load_customers_upsert.py
from psycopg2.extras import execute_values
from _utils import get_conn

BATCH_SIZE = 5000

def fetch_source_batches(batch_size=BATCH_SIZE):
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

def upsert_all():
    total = 0
    sql = """
        INSERT INTO stage.customers (customer_id, first_name, last_name, email)
        VALUES %s
        ON CONFLICT (customer_id) DO UPDATE SET
            first_name = EXCLUDED.first_name,
            last_name  = EXCLUDED.last_name,
            email      = EXCLUDED.email
    """
    with get_conn("dwh") as conn, conn.cursor() as cur:
        for rows in fetch_source_batches():
            execute_values(cur, sql, rows, page_size=1000)
            total += len(rows)
    print(f"Upsert done. Affected rows (attempted): {total}")

if __name__ == "__main__":
    upsert_all()
