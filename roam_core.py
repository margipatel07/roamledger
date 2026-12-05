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

def get_trip_summary(trip_id):
    conn = get_connection()
    trip_row = conn.execute(
        "SELECT id, title, destination, budget, days FROM trips WHERE id = ?",
        (int(trip_id),),
    ).fetchone()

    if trip_row is None:
        conn.close()
        return None

    total_row = conn.execute(
        "SELECT COALESCE(SUM(amount), 0) AS total_spent FROM expenses WHERE trip_id = ?",
        (int(trip_id),),
    ).fetchone()
    conn.close()

    budget = float(trip_row["budget"])
    days = int(trip_row["days"])
    total_spent = float(total_row["total_spent"])
    remaining_budget = budget - total_spent
    per_day_avg = (total_spent / days) if days > 0 else 0.0

    return {
        "trip_id": trip_row["id"],
        "title": trip_row["title"],
        "destination": trip_row["destination"],
        "budget": budget,
        "days": days,
        "total_spent": total_spent,
        "remaining_budget": remaining_budget,
        "per_day_avg": round(per_day_avg, 2),
    }