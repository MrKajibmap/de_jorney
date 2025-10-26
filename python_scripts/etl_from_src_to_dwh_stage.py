import psycopg2

# Подключение к src
conn_src = psycopg2.connect(
    dbname="source_crm",
    user="admin",
    password="admin",
    host="localhost",
    port="5440"
)
cursor_src = conn_src.cursor()

# Подключение ко dwh
conn_dwh = psycopg2.connect(
    dbname="dwh",
    user="admin",
    password="admin",
    host="localhost",
    port="5450"
)
cursor_dwh = conn_dwh.cursor()
try:
    cursor_src.execute("SELECT * FROM public.customers")
    rows = cursor_src.fetchall()
    # Выполняем ETL
    for row in rows:
        cursor_dwh.execute(f"INSERT INTO stage.customers (customer_id, first_name, last_name, email) VALUES (%s, %s, %s, %s)", row)
        conn_dwh.commit()
        print(f"Успешно загрузили данныe: {row}!")
except Exception as e:
    conn_dwh.rollback()
    print(f"Ошибка при загрузке данных!: {e}")

# Закрываем соединения
cursor_src.close()
conn_src.close()
cursor_dwh.close()
conn_dwh.close()