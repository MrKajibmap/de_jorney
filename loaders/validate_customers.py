# loaders/validate_customers.py
from _utils import get_conn

def one(cur, sql, params=None):
    cur.execute(sql, params or ())
    return cur.fetchone()[0]

def main():
    with get_conn("src") as src, src.cursor() as cs, \
         get_conn("dwh") as dwh, dwh.cursor() as cd:

        # 1) Счётчики
        src_cnt = one(cs, "select count(*) from public.customers")
        dwh_cnt = one(cd, "select count(*) from stage.customers")
        print(f"[counts] source={src_cnt}  dwh={dwh_cnt}  match={src_cnt == dwh_cnt}")

        # 2) Качество PK в DWH
        dwh_null_pk = one(cd, "select count(*) from stage.customers where customer_id is null")
        dwh_dup_pk  = one(cd, """
            select count(*) from (
              select customer_id, count(*) c
              from stage.customers
              group by customer_id
              having count(*) > 1
            ) t
        """)
        print(f"[dwh pk] nulls={dwh_null_pk}  duplicates={dwh_dup_pk}")

        # 4) Грубая «контрольная сумма» по данным (без учёта порядка)
        #    Сумма хэшей по строкам (ключ + поля)
        src_hash = one(cs, """
            select coalesce(sum(abs(hashtext(
                coalesce(customer_id::text,'') || '|' ||
                coalesce(first_name,'') || '|' ||
                coalesce(last_name,'')  || '|' ||
                coalesce(email,'')
            ))::bigint), 0)
            from public.customers
        """)
        dwh_hash = one(cd, """
            select coalesce(sum(abs(hashtext(
                coalesce(customer_id::text,'') || '|' ||
                coalesce(first_name,'') || '|' ||
                coalesce(last_name,'')  || '|' ||
                coalesce(email,'')
            ))::bigint), 0)
            from stage.customers
        """)
        print(f"[checksum] source={src_hash}  dwh={dwh_hash}  match={src_hash == dwh_hash}")

if __name__ == "__main__":
    main()

#
# Вариант B (чуть «профи»): временная таблица в DWH и SQL-сравнение там
#
# на коннекте к DWH создаём TEMP TABLE tmp_src_customers(...);
#
# батчами перечитываем source.public.customers и заливаем в tmp_src_customers (через execute_values);
#
# затем одним SQL в DWH сравниваем tmp_src_customers с stage.customers;
#
# по завершении TEMP уйдёт сам.
#
# Мини-скелет:
#
# from psycopg2.extras import execute_values
# from _utils import get_conn
#
# def stream_source_batches(cs, batch=50000):
#     cs.execute("select customer_id, first_name, last_name, email from public.customers order by customer_id")
#     while True:
#         rows = cs.fetchmany(batch)
#         if not rows: break
#         yield rows
#
# with get_conn("src") as src, src.cursor(name="src_stream") as cs, \
#      get_conn("dwh") as dwh, dwh.cursor() as cd:
#
#     # 1) temp-таблица в DWH
#     cd.execute("""
#         create temp table tmp_src_customers(
#             customer_id int primary key,
#             first_name varchar(50),
#             last_name  varchar(50),
#             email      varchar(100)
#         ) on commit drop
#     """)
#
#     # 2) заливка данных из source в temp
#     for rows in stream_source_batches(cs, batch=50000):
#         execute_values(cd,
#             "insert into tmp_src_customers (customer_id, first_name, last_name, email) values %s",
#             rows, page_size=1000)
#
#     # 3) SQL сравнение в DWH
#     cd.execute("""
#         with joined as (
#           select coalesce(s.customer_id, d.customer_id) as id,
#                  s.first_name as s_first, d.first_name as d_first,
#                  s.last_name  as s_last,  d.last_name  as d_last,
#                  s.email      as s_email, d.email      as d_email
#           from tmp_src_customers s
#           full join stage.customers d using (customer_id)
#         )
#         select id, s_first, d_first, s_last, d_last, s_email, d_email
#         from joined
#         where
#           id is null
#           or s_first is distinct from d_first
#           or s_last  is distinct from d_last
#           or s_email is distinct from d_email
#         limit 10
#     """)
#     for r in cd.fetchall():
#         print("diff:", r)
#
#
# Плюсы: сравнение делает сама БД, экономия памяти, быстро. Минусы: чуть больше кода.