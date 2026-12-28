from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3
from pathlib import Path

app = Flask(__name__)
app.secret_key = "change-this-secret-key-before-deployment"
DB_PATH = Path(__file__).with_name("placement_portal.db")


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT NOT NULL,
            question TEXT NOT NULL,
            option_a TEXT NOT NULL,
            option_b TEXT NOT NULL,
            option_c TEXT NOT NULL,
            option_d TEXT NOT NULL,
            answer TEXT NOT NULL,
            explanation TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            category TEXT NOT NULL,
            score INTEGER NOT NULL,
            total INTEGER NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(student_id) REFERENCES students(id)
        );
        """)
        count = db.execute("SELECT COUNT(*) FROM questions").fetchone()[0]
        if count == 0:
            sample_questions = [
                ("Aptitude", "A number increased by 20% becomes 120. What was the original number?", "90", "100", "110", "115", "B", "120 / 1.20 = 100."),
                ("Aptitude", "What is 25% of 240?", "40", "50", "60", "80", "C", "0.25 × 240 = 60."),
                ("Aptitude", "Find the next number: 2, 4, 8, 16, ...", "18", "24", "30", "32", "D", "Each number is multiplied by 2."),
                ("Coding", "Which Python keyword is used to define a function?", "func", "def", "function", "define", "B", "Python uses the def keyword."),
                ("Coding", "Which data type stores True or False?", "int", "str", "bool", "list", "C", "bool is Python's Boolean data type."),
                ("Coding", "What is the index of the first item in a Python list?", "0", "1", "-1", "2", "A", "Python lists use zero-based indexing."),
                ("Interview", "What does DBMS stand for?", "Data Backup Management System", "Database Management System", "Digital Base Management Software", "Data Build Management System", "B", "DBMS means Database Management System."),
                ("Interview", "Which of these is an example of an operating system?", "Python", "HTML", "Linux", "SQL", "C", "Linux is an operating system.")
            ]
            db.executemany("""INSERT INTO questions
                (category, question, option_a, option_b, option_c, option_d, answer, explanation)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)""", sample_questions)


@app.route("/")
def home():
    if "student_id" in session:
        return redirect(url_for("dashboard"))
    return render_template("home.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"].strip()
        email = request.form["email"].strip().lower()
        password = request.form["password"]
        if not name or not email or len(password) < 6:
            flash("Enter your name and email. Password must have at least 6 characters.")
            return redirect(url_for("register"))
        try:
            with get_db() as db:
                db.execute("INSERT INTO students (name, email, password) VALUES (?, ?, ?)",
                           (name, email, password))
            flash("Account created. Please log in.")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("That email is already registered.")
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"].strip().lower()
        password = request.form["password"]
        with get_db() as db:
            student = db.execute("SELECT * FROM students WHERE email=? AND password=?",
                                 (email, password)).fetchone()
        if student:
            session["student_id"] = student["id"]
            session["student_name"] = student["name"]
            return redirect(url_for("dashboard"))
        flash("Incorrect email or password.")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


def login_required():
    if "student_id" not in session:
        flash("Please log in first.")
        return False
    return True


@app.route("/dashboard")
def dashboard():
    if not login_required():
        return redirect(url_for("login"))
    with get_db() as db:
        results = db.execute(
            "SELECT * FROM results WHERE student_id=? ORDER BY created_at DESC",
            (session["student_id"],)).fetchall()
        totals = db.execute(
            "SELECT COUNT(*) AS tests, COALESCE(SUM(score),0) AS score, "
            "COALESCE(SUM(total),0) AS total FROM results WHERE student_id=?",
            (session["student_id"],)).fetchone()
    percentage = round((totals["score"] / totals["total"]) * 100) if totals["total"] else 0
    return render_template("dashboard.html", results=results, totals=totals, percentage=percentage)


@app.route("/practice")
def practice():
    if not login_required():
        return redirect(url_for("login"))
    categories = ["Aptitude", "Coding", "Interview"]
    category = request.args.get("category", "Aptitude")
    if category not in categories:
        category = "Aptitude"
    with get_db() as db:
        questions = db.execute("SELECT * FROM questions WHERE category=? ORDER BY id",
                               (category,)).fetchall()
    return render_template("practice.html", questions=questions, category=category)


@app.route("/submit-test", methods=["POST"])
def submit_test():
    if not login_required():
        return redirect(url_for("login"))
    category = request.form.get("category", "Aptitude")
    with get_db() as db:
        questions = db.execute("SELECT * FROM questions WHERE category=?", (category,)).fetchall()
        score = sum(1 for q in questions if request.form.get(str(q["id"])) == q["answer"])
        total = len(questions)
        if total:
            db.execute("INSERT INTO results (student_id, category, score, total) VALUES (?, ?, ?, ?)",
                       (session["student_id"], category, score, total))
    return render_template("result.html", score=score, total=total, category=category,
                           questions=questions, answers=request.form)


@app.route("/resources")
def resources():
    if not login_required():
        return redirect(url_for("login"))
    return render_template("resources.html")


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
