from flask import Flask, flash, redirect, render_template, request, session, url_for
import os

try:
    from google import genai
except ImportError:
    genai = None
import roam_core

app = Flask(__name__)
app.secret_key = "dev-secret-key"
def generate_gemini_reply(context_text: str, prompt: str) -> str:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if api_key and genai is not None:
        try:
            client = genai.Client(api_key=api_key)
            full_prompt = (
                "You are RoamLedger's travel finance assistant. "
                "Give a clear, detailed, practical, and well-structured response "
                "in plain text (no markdown tables or code blocks) using the trip data below.\n\n"
                f"Trip Data:\n{context_text}\n\n"
                f"User Question: {prompt}\n\n"
                "Include:\n"
                "1. Budget & per-person / per-day breakdown\n"
                "2. Category-wise spending plan (stay, food, local transit, buffer)\n"
                "3. Group expense splitting & practical money-saving tips"
            )
            response = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=full_prompt,
            )
            if getattr(response, "text", None):
                return response.text.strip()
        except Exception as e:
                print("GEMINI ERROR:", e)

    return (
        f"{context_text}\n\n"
        f"Detailed Action Plan for '{prompt}':\n"
        "1. Per-Person & Daily Pacing: Divide remaining funds evenly across members and days, "
        "keeping a slightly lighter spend on the first and last days for transit.\n"
        "2. Category Allocation: Prioritize stay and local transport first, set a firm daily cap "
        "for food/snacks, and hold 10-15% aside as an emergency buffer.\n"
        "3. Group Tracking: Log shared expenses right away with 'paid_by' so settlements stay "
        "clear at the end of the trip."
    )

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
            people_map = session.get("trip_people", {})
            people_val = int(people_map.get(str(t["id"]), s.get("people") or 1) or 1)
            s["people"] = people_val
            s["per_person_budget"] = round((s.get("budget", 0) or 0) / people_val, 2)
            s["per_person_left"] = round((s.get("remaining_budget", 0) or 0) / people_val, 2)
            summaries.append(s)
    return render_template("index.html", trips=trips, summaries=summaries)


@app.route("/trips", methods=["POST"])
def add_trip():
    title = request.form.get("title", "").strip()
    destination = request.form.get("destination", "").strip()
    budget_text = request.form.get("budget", "").strip()
    days_text = request.form.get("days", "").strip()
    people_text = request.form.get("people", "1").strip()
   
    if not title or not destination:
        flash("Please enter trip title and destination.")
        return redirect(url_for("index"))

    try:
        budget = float(budget_text)
        days = int(days_text)
        people = int(people_text) if people_text else 1
    except ValueError:
        flash("Budget and days must be valid numbers.")
        return redirect(url_for("index"))

    if budget <= 0 or days <= 0:
        flash("Budget and days should be greater than zero.")
        return redirect(url_for("index"))
    if people <= 0:
        flash("Number of people must be at least 1.")
        return redirect(url_for("index"))

    trip_id = roam_core.add_trip(title, destination, budget, days)
    trip_people = session.get("trip_people", {})
    trip_people[str(trip_id)] = people
    session["trip_people"] = trip_people
    flash("New trip created.")
    return redirect(url_for("trip_detail", trip_id=trip_id))


@app.route("/trips/<int:trip_id>")
def trip_detail(trip_id):
    summary = roam_core.get_trip_summary(trip_id)
    if not summary:
        flash("Trip not found.")
        return redirect(url_for("index"))

    expenses = roam_core.get_trip_expenses(trip_id)
    people_val = int(session.get("trip_people", {}).get(str(trip_id), summary.get("people") or 1) or 1)
    summary["people"] = people_val
    summary["per_person_budget"] = round((summary.get("budget", 0) or 0) / people_val, 2)
    summary["per_person_left"] = round((summary.get("remaining_budget", 0) or 0) / people_val, 2)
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
@app.route("/ask-ai", methods=["POST"])
def ask_ai_home():
    prompt = request.form.get("prompt", "").strip()
    trips = roam_core.get_all_trips()
    summaries = []
    people_map = session.get("trip_people", {})

    for t in trips:
        s = roam_core.get_trip_summary(t["id"])
        if s:
            people_val = int(people_map.get(str(t["id"]), s.get("people") or 1) or 1)
            s["people"] = people_val
            s["per_person_budget"] = round((s.get("budget", 0) or 0) / people_val, 2)
            s["per_person_left"] = round((s.get("remaining_budget", 0) or 0) / people_val, 2)
            summaries.append(s)

    if not prompt:
        flash("Please enter a question for the AI assistant.")
        return render_template("index.html", trips=trips, summaries=summaries, ai_response=None)

    total_budget = sum((s.get("budget", 0) or 0) for s in summaries)
    total_spent = sum((s.get("total_spent", 0) or 0) for s in summaries)
    total_left = sum((s.get("remaining_budget", 0) or 0) for s in summaries)

    context_text = (
        f"Total Trips: {len(summaries)} | Total Budget: {total_budget} | "
        f"Total Spent: {total_spent} | Total Remaining: {total_left}"
    )
    ai_response = generate_gemini_reply(context_text, prompt)

    return render_template(
        "index.html",
        trips=trips,
        summaries=summaries,
        ai_response=ai_response,
    )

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

    people_val = int(session.get("trip_people", {}).get(str(trip_id), summary.get("people") or 1) or 1)
    remaining = summary.get("remaining_budget", 0) or 0
    days = summary.get("days", 1) or 1
    per_person_left = round(remaining / people_val, 2) if people_val > 0 else remaining
    per_day_left = round(remaining / days, 2) if days > 0 else remaining

    budget = summary.get("budget", 0) or 0
    spent = summary.get("total_spent", 0) or 0
    per_person_budget = round(budget / people_val, 2) if people_val > 0 else budget

    context_text = (
        f"Trip: {summary.get('title')} ({summary.get('destination')}) | "
        f"Days: {days} | People: {people_val} | "
        f"Budget: {budget} (~{per_person_budget}/person) | "
        f"Spent: {spent} | Remaining: {remaining} "
        f"(~{per_person_left}/person, ~{per_day_left}/day)"
    )
    ai_response = generate_gemini_reply(context_text, prompt)

    return render_template(
        "trip_detail.html",
        summary=summary,
        expenses=expenses,
        ai_response=ai_response,
    )

if __name__ == "__main__":
    app.run(debug=True)
