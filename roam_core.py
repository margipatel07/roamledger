import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "roamledger.db"


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn
def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn
def add_trip(title, destination, budget, days):
    conn = get_connection()
    cursor = conn.execute(
        (title, destination, float(budget), int(days)),
    )
    conn.commit()
    trip_id = cursor.lastrowid
    conn.close()
    return trip_id