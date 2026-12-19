import json
import os
import sqlite3
import urllib.request
import uuid
from flask import Flask, redirect, render_template, request, url_for

app = Flask(__name__)

DB = "portfolios.db"
UPLOAD_DIR = os.path.join("static", "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)


def init_db():
    con = sqlite3.connect(DB)
    cur = con.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS portfolio (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            uuid TEXT,
            name TEXT,
            bio TEXT,
            github TEXT,
            telegram TEXT,
            avatar TEXT,
            skills TEXT
        )
    """)
    con.commit()
    con.close()


def get_db():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con


def parse_github_user(raw_github):
    if not raw_github:
        return ""
    s = raw_github.strip().rstrip("/")
    if "github.com/" in s:
        s = s.split("github.com/", 1)[1]
    return s.split("/")[0].lstrip("@")


def fetch_github_repos(raw_github):
    username = parse_github_user(raw_github)
    if not username:
        return []

    url = f"https://api.github.com/users/{username}/repos?sort=updated&per_page=10"
    req = urllib.request.Request(url, headers={"User-Agent": "flask-portfolio"})
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data if isinstance(data, list) else []
    except Exception as e:
        print("GitHub API error:", e)
        return []


@app.route("/")
def all_portfolios():
    selected_skill = request.args.get("skill", "").strip()

    con = get_db()
    rows = con.execute("SELECT * FROM portfolio ORDER BY id DESC").fetchall()
    con.close()

    all_skills = set()
    portfolios = []

    for row in rows:
        skills_list = [s.strip() for s in (row["skills"] or "").split(",") if s.strip()]
        for s in skills_list:
            all_skills.add(s)

        if selected_skill and selected_skill not in skills_list:
            continue

        portfolios.append({
            "uuid": row["uuid"],
            "name": row["name"],
            "bio": row["bio"],
            "avatar": row["avatar"],
            "skills": skills_list,
        })

    return render_template(
        "all_portfolios.html",
        portfolios=portfolios,
        all_skills=sorted(all_skills),
        selected_skill=selected_skill,
    )


@app.route("/create", methods=["GET", "POST"])
def create():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        bio = request.form.get("bio", "").strip()
        telegram = request.form.get("telegram", "").strip()
        github = request.form.get("github", "").strip()
        skills = request.form.get("skills", "").strip()

        avatar = "placeholder.png"
        file = request.files.get("avatar")
        if file and file.filename:
            ext = os.path.splitext(file.filename)[1].lower()
            if ext in {".png", ".jpg", ".jpeg", ".gif", ".webp"}:
                fname = f"{uuid.uuid4().hex}{ext}"
                file.save(os.path.join(UPLOAD_DIR, fname))
                avatar = f"uploads/{fname}"

        user_uuid = uuid.uuid4().hex[:8]

        con = get_db()
        con.execute(
            """
            INSERT INTO portfolio (uuid, name, bio, github, telegram, avatar, skills)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (user_uuid, name, bio, github, telegram, avatar, skills),
        )
        con.commit()
        con.close()

        return redirect(url_for("user_portfolio", user_uuid=user_uuid))

    return render_template("create.html")


@app.route("/u/<user_uuid>")
def user_portfolio(user_uuid):
    con = get_db()
    user = con.execute("SELECT * FROM portfolio WHERE uuid = ?", (user_uuid,)).fetchone()
    con.close()

    if not user:
        return "Пользователь не найден", 404

    repos = fetch_github_repos(user["github"])
    skills = [x.strip() for x in (user["skills"] or "").split(",") if x.strip()]

    return render_template("portfolio.html", user=user, repos=repos, skills=skills)


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
