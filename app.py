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