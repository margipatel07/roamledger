from flask import Flask, flash, redirect, render_template, request, url_for
import roam_core

app = Flask(__name__)
app.secret_key = "dev-secret-key"


def init_db():
    conn = roam_core.get_connection()
    with open("schema.sql", "r", encoding="utf-8") as f:
        conn.executescript(f.read())
    conn.commit()
    conn.close()


init_db()

@app.route("/")
def index():
    trips = roam_core.get_all_trips()
    summaries = []
    for t in trips:
        s = roam_core.get_trip_summary(t["id"])
        if s:
            summaries.append(s)
    return render_template("index.html", trips=trips, summaries=summaries)


@app.route("/trips", methods=["POST"])
def add_trip():
    title = request.form.get("title", "").strip()
    destination = request.form.get("destination", "").strip()
    budget_text = request.form.get("budget", "").strip()
    days_text = request.form.get("days", "").strip()

    if not title or not destination:
        flash("Please enter trip title and destination.")
        return redirect(url_for("index"))

    try:
        budget = float(budget_text)
        days = int(days_text)
    except ValueError:
        flash("Budget and days must be valid numbers.")
        return redirect(url_for("index"))

    if budget <= 0 or days <= 0:
        flash("Budget and days should be greater than zero.")
        return redirect(url_for("index"))

    trip_id = roam_core.add_trip(title, destination, budget, days)
    flash("New trip created.")
    return redirect(url_for("trip_detail", trip_id=trip_id))