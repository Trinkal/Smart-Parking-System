from flask import Flask, render_template, request, redirect, session
import sqlite3
from datetime import datetime
import os

app = Flask(__name__)
app.secret_key = "smartparking"

# Absolute path for database
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "parking.db")

# ---------------- DATABASE CONNECTION ----------------
def get_db():
    con = sqlite3.connect(DATABASE, timeout=30, check_same_thread=False)
    con.row_factory = sqlite3.Row
    return con

# ---------------- DATABASE INITIALIZATION ----------------
def init_db():
    with sqlite3.connect(DATABASE) as con:
        cur = con.cursor()

        # Users Table
        cur.execute("""
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            vehicle TEXT,
            username TEXT UNIQUE,
            password TEXT
        )
        """)

        # Parking Table
        cur.execute("""
        CREATE TABLE IF NOT EXISTS parking(
            slot INTEGER PRIMARY KEY,
            status TEXT,
            vehicle TEXT,
            entry_time TEXT,
            exit_time TEXT,
            user_id INTEGER
        )
        """)

        con.commit()

init_db()

# ---------------- HOME PAGE ----------------
@app.route("/")
def home():
    return render_template("home.html")

# ---------------- ADMIN LOGIN ----------------
@app.route("/admin", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        if username == "admin" and password == "123":
            session["admin"] = True
            return redirect("/admin_dashboard")
        else:
            return render_template("admin_login.html",
                                   error="Invalid Credentials")

    return render_template("admin_login.html")

# ---------------- ADMIN DASHBOARD ----------------
@app.route("/admin_dashboard", methods=["GET", "POST"])
def admin_dashboard():
    if "admin" not in session:
        return redirect("/admin")

    with get_db() as con:
        cur = con.cursor()

        if request.method == "POST":
            slots = int(request.form.get("slots", 0))

            # Reset old slots
            cur.execute("DELETE FROM parking")

            # Add new slots
            for i in range(1, slots + 1):
                cur.execute("""
                    INSERT INTO parking
                    (slot, status, vehicle, entry_time, exit_time, user_id)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (i, "Free", "", "", "", None))

            con.commit()

        cur.execute("SELECT * FROM parking ORDER BY slot")
        parking = cur.fetchall()

    return render_template("admin_dashboard.html", parking=parking)

# ---------------- USER REGISTRATION ----------------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"]
        vehicle = request.form["vehicle"]
        username = request.form["username"]
        password = request.form["password"]

        try:
            with get_db() as con:
                cur = con.cursor()
                cur.execute("""
                    INSERT INTO users (name, vehicle, username, password)
                    VALUES (?, ?, ?, ?)
                """, (name, vehicle, username, password))
                con.commit()
                return redirect("/user_login")

        except sqlite3.IntegrityError:
            return render_template("register.html",
                                   error="Username already exists")

    return render_template("register.html")

# ---------------- USER LOGIN ----------------
@app.route("/user_login", methods=["GET", "POST"])
def user_login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        with get_db() as con:
            cur = con.cursor()
            cur.execute("""
                SELECT * FROM users
                WHERE username=? AND password=?
            """, (username, password))
            user = cur.fetchone()

        if user:
            session["user"] = user["id"]
            session["vehicle"] = user["vehicle"]
            return redirect("/user_dashboard")
        else:
            return render_template("user_login.html",
                                   error="Invalid Credentials")

    return render_template("user_login.html")

# ---------------- USER DASHBOARD ----------------
@app.route("/user_dashboard")
def user_dashboard():
    if "user" not in session:
        return redirect("/user_login")

    with get_db() as con:
        cur = con.cursor()
        cur.execute("SELECT * FROM parking ORDER BY slot")
        parking = cur.fetchall()

    return render_template("user_dashboard.html", parking=parking)

# ---------------- PARK VEHICLE ----------------
@app.route("/park", methods=["POST"])
def park():
    if "user" not in session:
        return redirect("/user_login")

    with get_db() as con:
        cur = con.cursor()

        # 🔹 Check if the user's vehicle is already parked
        cur.execute("""
            SELECT slot FROM parking
            WHERE user_id=? AND status='Occupied'
        """, (session["user"],))
        already_parked = cur.fetchone()

        if already_parked:
            return """
            <script>
                alert('Your vehicle is already parked!');
                window.location.href='/user_dashboard';
            </script>
            """

        # 🔹 Find a free slot
        cur.execute("""
            SELECT slot FROM parking
            WHERE status='Free'
            ORDER BY slot
            LIMIT 1
        """)
        slot = cur.fetchone()

        if slot is None:
            return """
            <script>
                alert('No parking slots available!');
                window.location.href='/user_dashboard';
            </script>
            """

        # 🔹 Park the vehicle
        entry_time = datetime.now().strftime("%d-%m-%Y %H:%M:%S")

        cur.execute("""
            UPDATE parking
            SET status='Occupied',
                vehicle=?,
                entry_time=?,
                exit_time='',
                user_id=?
            WHERE slot=?
        """, (
            session["vehicle"],
            entry_time,
            session["user"],
            slot[0]
        ))

        con.commit()

    return redirect("/user_dashboard")

# ---------------- EXIT VEHICLE ----------------
@app.route("/exit_vehicle", methods=["POST"])
def exit_vehicle():
    if "user" not in session:
        return redirect("/user_login")

    with get_db() as con:
        cur = con.cursor()

        cur.execute("""
            SELECT slot FROM parking
            WHERE user_id=? AND status='Occupied'
        """, (session["user"],))
        slot = cur.fetchone()

        if not slot:
            return """
            <script>
                alert('No parked vehicle found!');
                window.location.href='/user_dashboard';
            </script>
            """

        exit_time = datetime.now().strftime("%d-%m-%Y %H:%M:%S")

        cur.execute("""
            UPDATE parking
            SET status='Free',
                vehicle='',
                entry_time='',
                exit_time=?,
                user_id=NULL
            WHERE slot=?
        """, (exit_time, slot[0]))

        con.commit()

    return redirect("/user_dashboard")
# ---------------- LOGOUT ----------------
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

# ---------------- RUN APPLICATION ----------------
if __name__ == "__main__":
    app.run(debug=True, use_reloader=False)

