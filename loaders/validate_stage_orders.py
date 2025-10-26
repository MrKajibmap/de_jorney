# loaders/validate_stage_orders.py
from _utils import get_conn

def one(cur, sql, params=None):
    cur.execute(sql, params or ())
    return cur.fetchone()[0]

def main():
    with get_conn("dwh") as conn, conn.cursor() as c:
        print("== stage.orders validation ==")

        # 1) базовые счётчики
        n = one(c, "select count(*) from stage.orders")
        print(f"[count] rows={n}")

        # 2) первичный ключ: null/дубликаты по order_id
        null_pk = one(c, "select count(*) from stage.orders where order_id is null")
        dup_pk  = one(c, """
            select coalesce(sum(cnt - 1), 0)
            from (
              select order_id, count(*) cnt
              from stage.orders
              group by order_id
              having count(*) > 1
            ) t
        """)
        print(f"[pk] nulls={null_pk} duplicates={dup_pk}")

        # 3) not null по важным полям
        null_ts  = one(c, "select count(*) from stage.orders where order_ts is null")
        null_cid = one(c, "select count(*) from stage.orders where customer_id is null")
        null_amt = one(c, "select count(*) from stage.orders where amount is null")
        print(f"[not-null] order_ts={null_ts} customer_id={null_cid} amount={null_amt}")

        # 4) бизнес-правила: сумма ≥ 0 (есть CHECK, но сверим данные)
        neg_amt = one(c, "select count(*) from stage.orders where amount < 0")
        print(f"[rules] negative_amounts={neg_amt}")

        # 5) диапазон дат (находим явные артефакты)
        min_ts = one(c, "select min(order_ts) from stage.orders")
        max_ts = one(c, "select max(order_ts) from stage.orders")
        print(f"[range] order_ts min={min_ts} max={max_ts}")

        # 6) ссылка на покупателей (кардинальность)
        # сколько заказов с отсутствующим customer_id в stage.customers
        missing_cust = one(c, """
            select count(*) 
            from stage.orders o
            left join stage.customers c on c.customer_id = o.customer_id
            where c.customer_id is null
        """)
        print(f"[fk-like] orders_with_missing_customer={missing_cust}")

        # 7) агрегаты для быстрой sanity-проверки
        sum_amt = one(c, "select coalesce(sum(amount),0) from stage.orders")
        avg_amt = one(c, "select coalesce(avg(amount),0) from stage.orders")
        print(f"[agg] sum_amount={sum_amt} avg_amount={avg_amt}")

        # 8) выборка подозрительных строк (покажем до 5 примеров)
        c.execute("""
            (
              select order_id, order_ts, customer_id, amount, 'dup_pk' as issue
              from (
                select order_id
                from stage.orders
                group by order_id having count(*) > 1
              ) d join stage.orders o using(order_id)
              limit 5
            )
            union all
            (
              select order_id, order_ts, customer_id, amount, 'neg_amount'
              from stage.orders where amount < 0
              limit 5
            )
            union all
            (
              select order_id, order_ts, customer_id, amount, 'missing_customer'
              from stage.orders o
              left join stage.customers c on c.customer_id = o.customer_id
              where c.customer_id is null
              limit 5
            );
        """)
        examples = c.fetchall()
        print(f"[samples] issues_found={len(examples)} (show up to 15)")
        for r in examples:
            print("  ", r)

if __name__ == "__main__":
    main()
