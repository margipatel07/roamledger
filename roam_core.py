import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "roamledger.db"

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn

def add_trip(title, destination, budget, days):
    conn = get_connection()
    cursor = conn.execute(
        "INSERT INTO trips (title, destination, budget, days) VALUES (?, ?, ?, ?)",
        (title, destination, float(budget), int(days)),
    )
    conn.commit()
    trip_id = cursor.lastrowid
    conn.close()
    return trip_id

def get_all_trips():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM trips ORDER BY id DESC").fetchall()
    conn.close()
    return [dict(row) for row in rows]

def add_expense(trip_id, paid_by, category, amount):
    conn = get_connection()
    cursor = conn.execute(
        "INSERT INTO expenses (trip_id, paid_by, category, amount) VALUES (?, ?, ?, ?)",
        (int(trip_id), paid_by, category, float(amount)),
    )
    conn.commit()
    expense_id = cursor.lastrowid
    conn.close()
    return expense_id

def get_trip_expenses(trip_id):
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM expenses WHERE trip_id = ? ORDER BY id DESC",
        (int(trip_id),),
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]