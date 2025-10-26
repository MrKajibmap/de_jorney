pip install dbt-postgres psycopg2-binary python-dotenv

1. docker-compose
2. 2 db pg + schema для одного объекта
3. .env
4. requirements
5. loaders = _utils
6. load_customers_full.py -
        psycopg2
        while -> yield
        ddl
        dml
        transactions
        with
        cur.itersize = BATCH_SIZE = 5к

7.  loaders/load_customers_upsert.py
        upsert - ON CONFLICT (customer_id) DO UPDATE SET
        execute_values(cur, sql, rows, page_size=1000)
        FETCH FORWARD 5000
        Именованный курсор vs неименованный в psycopg2
8. быстрая валидация данных
    CTE - with joined as (
    IS DISTINCT FROM корректно сравнивает с учётом NULL (в отличие от =)
    «Контрольная сумма» — эвристика (не крипто-хэш)

9. DDS-scheme create
10. scd2 to dds loader
11. dm view
12. function для захвата PIT customer_sk
12. Создание объектов orders + orders_items + view (обзее для выгрузки в dwh) на src
13. добавляем stage + dds факт (продажа)
14. наполняем данными (включая определение  customer_sk через функцию) - load_stage_orders.py
    + batch_dttm

15. validate_stage_orders.py

Факты:

1 Загрузка stage.orders_snapshots +
Подготовим минимальный лоадер (full/UPSERT), который кладёт заказы в stage.orders_snapshots с batch_dttm.

2 DDS: доработаем dim_customer_scd2 +
Закрепим ограничения (exclusion constraint на пересечения, CHECK’и), финализируем лоадер с единым as_of и добавим view dds.v_customer_current.

3 Факт dds.fact_sales +
DDL + загрузчик (insert новых / update изменившихся), PIT-резолв customer_sk по order_ts. Мини-набор проверок консистентности.

8 Автоматизация
Makefile цели (stage_load, dds_dim_customer, fact_sales), простая CI (GitHub Actions) с psql/скриптами и быстрыми проверками.

9 Документация и runbook
README с «как запустить», схема слоёв (stage→dds), чек-листы валидаций, частые ошибки и их фиксы.

10 (Опционально) dbt-обвязка
Обернём слой DDS и факт в dbt-модели и тесты, чтобы получить артефакты/доки и единый запуск dbt build.

10 Производительность и операционка
Пакетные размеры, индексы, анализ планов, вакуум/анализ, транзакционные границы, безопасный full-refresh через временные таблицы и swap.
