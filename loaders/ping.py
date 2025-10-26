from _utils import get_conn

def check_table(conn, schema, table):
    with conn.cursor() as cur:
        cur.execute("""
            select 1
            from information_schema.tables
            where table_schema=%s and table_name=%s
        """, (schema, table))
        return cur.fetchone() is not None

def main():
    with get_conn("src") as c_src:
        assert check_table(c_src, "public", "customers"), "Нет таблицы source.public.customers"
        print("OK: source → public.customers")

    with get_conn("dwh") as c_dwh:
        assert check_table(c_dwh, "stage", "customers"), "Нет таблицы dwh.stage.customers"
        print("OK: dwh → stage.customers")

if __name__ == "__main__":
    main()
