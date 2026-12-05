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


@app.route("/trips/<int:trip_id>")
def trip_detail(trip_id):
    summary = roam_core.get_trip_summary(trip_id)
    if not summary:
        flash("Trip not found.")
        return redirect(url_for("index"))

    expenses = roam_core.get_trip_expenses(trip_id)
    return render_template("trip_detail.html", summary=summary, expenses=expenses)

@app.route("/trips/<int:trip_id>/expenses", methods=["POST"])
def add_expense(trip_id):
    summary = roam_core.get_trip_summary(trip_id)
    if not summary:
        flash("Trip not found.")
        return redirect(url_for("index"))

    paid_by = request.form.get("paid_by", "").strip()
    category = request.form.get("category", "").strip()
    amount_text = request.form.get("amount", "").strip()

    if not paid_by or not category:
        flash("Please enter who paid and the category.")
        return redirect(url_for("trip_detail", trip_id=trip_id))

    try:
        amount = float(amount_text)
    except ValueError:
        flash("Expense amount must be a valid number.")
        return redirect(url_for("trip_detail", trip_id=trip_id))

    if amount <= 0:
        flash("Expense amount must be greater than zero.")
        return redirect(url_for("trip_detail", trip_id=trip_id))

    roam_core.add_expense(trip_id, paid_by, category, amount)
    flash("Expense added.")
    return redirect(url_for("trip_detail", trip_id=trip_id))

@app.route("/trips/<int:trip_id>/ask-ai", methods=["POST"])
def ask_ai(trip_id):
    summary = roam_core.get_trip_summary(trip_id)
    if not summary:
        flash("Trip not found.")
        return redirect(url_for("index"))

    expenses = roam_core.get_trip_expenses(trip_id)
    prompt = request.form.get("prompt", "").strip()

    if not prompt:
        flash("Please enter a question for the AI assistant.")
        return render_template(
            "trip_detail.html",
            summary=summary,
            expenses=expenses,
            ai_response=None,
        )

    ai_response = (
        f"Budget: {summary['budget']} | Spent: {summary['total_spent']} | "
        f"Remaining: {summary['remaining_budget']}. "
        f"Tip for '{prompt}': Keep daily spending within {summary['per_day_avg']} per day."
    )

    return render_template(
        "trip_detail.html",
        summary=summary,
        expenses=expenses,
        ai_response=ai_response,
    )

if __name__ == "__main__":
    app.run(debug=True)