import os
from flask import Flask, flash, jsonify, redirect, render_template, request, session, url_for
import roam_core

try:
    from google import genai
except ImportError:
    genai = None

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "dev-secret-key")

PRESET_TRIPS = [
    {
        "id": "preset-1",
        "name": "Coastal Getaway",
        "destination": "Goa",
        "days": 4,
        "budget": 18000,
        "mode": "Train / Cab",
        "image": "https://images.unsplash.com/photo-1512343879784-a960bf40e7f2?auto=format&fit=crop&w=800&q=80",
    },
    {
        "id": "preset-2",
        "name": "Hill & Heritage Escape",
        "destination": "Udaipur",
        "days": 3,
        "budget": 14000,
        "mode": "Bus / Cab",
        "image": "https://images.unsplash.com/photo-1599661046289-e31897846e41?auto=format&fit=crop&w=800&q=80",
    },
    {
        "id": "preset-3",
        "name": "Mountain Calm Retreat",
        "destination": "Manali",
        "days": 5,
        "budget": 22000,
        "mode": "Bus / Volvo",
        "image": "https://images.unsplash.com/photo-1626621341517-bbf3d9990a23?auto=format&fit=crop&w=800&q=80",
    },
]


def generate_gemini_reply(context_text: str, prompt: str) -> str:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if api_key and genai is not None:
        try:
            client = genai.Client(api_key=api_key)
            context_block = (
                f"Saved Trip Context (use ONLY if relevant to the user's question):\n{context_text}\n\n"
                if context_text
                else ""
            )
            full_prompt = (
                "You are RoamLedger's travel finance assistant. "
                "Answer ONLY the user's current travel question clearly in short, practical bullet points "
                "(no markdown tables, no code blocks, no ** bold markers, one clear point per line). "
                "Do not mix unrelated saved-trip numbers unless asked about existing saved trips.\n"
                f"{context_block}"
                f"User Question: {prompt}\n"
                "Include:\n"
                "- Practical budget & per-day / per-person plan\n"
                "- Stay, food, local transit, and buffer split\n"
                "- Smart money-saving and expense-tracking tips"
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
        f"- Plan for '{prompt}': Keep stay and local transit prioritized first.\n"
        f"- Budget split: Keep separate shares for stay, food, transit, and a 10-15% buffer.\n"
        f"- Expense tip: Log every shared cost with who paid so splitting stays simple."
    )


def _reply_to_points(reply_text: str) -> list[str]:
    points = []
    for line in (reply_text or "").splitlines():
        cleaned = line.replace("**", "").lstrip("-*•0123456789. ").strip()
        if cleaned:
            points.append(cleaned)
    return points or ["No points generated."]
def init_db():
    conn = roam_core.get_connection()
    with open("schema.sql", "r", encoding="utf-8") as f:
        conn.executescript(f.read())
    conn.commit()
    conn.close()


init_db()


def _build_summaries():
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
    return summaries


@app.route("/")
def index():
    summaries = _build_summaries()
    return render_template("index.html", summaries=summaries)


@app.route("/trips", methods=["GET", "POST"])
def trips_route():
    if request.method == "POST":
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
            flash("Budget, days, and people must be valid numbers.")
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

    summaries = _build_summaries()
    return render_template(
        "trip_detail.html",
        summary=None,
        expenses=[],
        saved_trips=summaries,
        preset_trips=PRESET_TRIPS,
    )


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

    return render_template(
        "trip_detail.html",
        summary=summary,
        expenses=expenses,
        saved_trips=_build_summaries(),
        preset_trips=PRESET_TRIPS,
    )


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

@app.route("/assistant")
def assistant_page():
    return render_template("assistant.html")


@app.route("/api/ai-plan", methods=["POST"])
def api_ai_plan():
    data = request.get_json(silent=True) or {}
    prompt = (data.get("prompt") or "").strip()
    context_text = (data.get("context") or "").strip()
    if not prompt:
        return jsonify({"points": ["Please type a trip question first."]}), 400

    if not context_text:
        summaries = _build_summaries()
        total_budget = sum((s.get("budget", 0) or 0) for s in summaries)
        total_spent = sum((s.get("total_spent", 0) or 0) for s in summaries)
        total_left = sum((s.get("remaining_budget", 0) or 0) for s in summaries)
        context_text = (
            f"Total Trips: {len(summaries)} | Total Budget: {total_budget} | "
            f"Total Spent: {total_spent} | Total Remaining: {total_left}"
        )

    reply = generate_gemini_reply(context_text, prompt)
    return jsonify({"points": _reply_to_points(reply)})


@app.route("/ask-ai", methods=["POST"])
def ask_ai_home():
    prompt = request.form.get("prompt", "").strip()
    summaries = _build_summaries()
    if not prompt:
        flash("Please enter a question for the AI assistant.")
        return redirect(url_for("index"))

    total_budget = sum((s.get("budget", 0) or 0) for s in summaries)
    total_spent = sum((s.get("total_spent", 0) or 0) for s in summaries)
    total_left = sum((s.get("remaining_budget", 0) or 0) for s in summaries)
    context_text = (
        f"Total Trips: {len(summaries)} | Total Budget: {total_budget} | "
        f"Total Spent: {total_spent} | Total Remaining: {total_left}"
    )
    ai_response = generate_gemini_reply(context_text, prompt)
    return render_template("index.html", summaries=summaries, ai_response=ai_response)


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
        return redirect(url_for("trip_detail", trip_id=trip_id))

    people_val = int(session.get("trip_people", {}).get(str(trip_id), summary.get("people") or 1) or 1)
    remaining = summary.get("remaining_budget", 0) or 0
    days = summary.get("days", 1) or 1
    budget = summary.get("budget", 0) or 0
    spent = summary.get("total_spent", 0) or 0
    per_person_budget = round(budget / people_val, 2) if people_val > 0 else budget
    per_person_left = round(remaining / people_val, 2) if people_val > 0 else remaining
    per_day_left = round(remaining / days, 2) if days > 0 else remaining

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
        saved_trips=_build_summaries(),
        preset_trips=PRESET_TRIPS,
    )


if __name__ == "__main__":
    app.run(debug=True)