import psycopg2
from faker import Faker

# Подключение к первой базе данных
conn_src = psycopg2.connect(
    dbname="source_crm",
    user="admin",
    password="admin",
    host="localhost",
    port="5440"
)
cursor_src = conn_src.cursor()

# Инициализация Faker
fake = Faker()

# Генерация данных для таблицы customers
for _ in range(5):
    first_name = fake.first_name()
    last_name = fake.last_name()
    email = fake.email()
    print(first_name, " / ", last_name, " / ", email)
    cursor_src.execute(
        "INSERT INTO public.customers (first_name, last_name, email) VALUES (%s, %s, %s)",
        (first_name, last_name, email)
    )
# Фиксация изменений и закрытие соединения
try:
    conn_src.commit()
    print(f"Успешная фиксация изменений!")
except Exception as e:
    conn_src.rollback()
    print(f"Ошибка при фиксации изменений - {e}!")

cursor_src.close()
conn_src.close()