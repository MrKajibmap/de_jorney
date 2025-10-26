import os
import psycopg2
from dotenv import load_dotenv

load_dotenv()

def get_conn(which: str):
    if which == "src":
        return psycopg2.connect(
            host=os.getenv("SRC_HOST"),
            port=os.getenv("SRC_PORT"),
            dbname=os.getenv("SRC_DB"),
            user=os.getenv("SRC_USER"),
            password=os.getenv("SRC_PWD"),
        )
    if which == "dwh":
        return psycopg2.connect(
            host=os.getenv("DWH_HOST"),
            port=os.getenv("DWH_PORT"),
            dbname=os.getenv("DWH_DB"),
            user=os.getenv("DWH_USER"),
            password=os.getenv("DWH_PWD"),
        )
    raise ValueError("which must be 'src' or 'dwh'")
