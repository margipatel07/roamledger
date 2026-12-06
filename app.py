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
            full_prompt = (
                "You are RoamLedger's travel finance assistant. "
                "Give a clear, practical, and well-structured response strictly in short bullet points "
                "(no markdown tables or code blocks, one clear point per line).\n"
                f"Trip Data:\n{context_text}\n\n"
                f"User Question: {prompt}\n"
                "Include:\n"
                "- Budget & per-person / per-day breakdown\n"
                "- Category-wise plan (stay, food, local transit, buffer)\n"
                "- Practical money-saving & group expense tips"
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
        f"- Budget tip: Reserve 10-15% as a trip buffer and track shared costs with paid_by.\n"
        f"- Set GEMINI_API_KEY in environment variables for live Gemini point-wise answers."
    )


def _reply_to_points(reply_text: str) -> list[str]:
    points = [
        line.lstrip("-*•0123456789. ").strip()
        for line in (reply_text or "").splitlines()
        if line.strip()
    ]
    return points or ["No points generated."]