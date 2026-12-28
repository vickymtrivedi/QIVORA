from flask import Flask, render_template, request, redirect, url_for, session
from functools import wraps
from database import get_db_connection, create_tables
from config import SECRET_KEY, ADMIN_USERNAME, ADMIN_PASSWORD

app = Flask(__name__)
app.secret_key = SECRET_KEY

create_tables()


def login_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if not session.get("admin_logged_in"):
            return redirect(url_for("login"))
        return function(*args, **kwargs)
    return wrapper


@app.route("/")
def home():
    return render_template("booking.html")


@app.route("/book", methods=["POST"])
def book():
    name = request.form.get("name", "").strip()
    mobile = request.form.get("mobile", "").strip()
    service = request.form.get("service", "").strip()

    if not name or not mobile.isdigit() or len(mobile) != 10 or not service:
        return "Invalid booking details", 400

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        "INSERT INTO users (name, mobile) VALUES (?, ?)",
        (name, mobile)
    )

    user_id = cursor.lastrowid

    cursor.execute("SELECT COUNT(*) FROM tokens")
    token_count = cursor.fetchone()[0] + 1

    token_number = f"A-{token_count:03d}"

    cursor.execute(
        """INSERT INTO tokens
        (token_number, user_id, service, status)
        VALUES (?, ?, ?, 'Waiting')""",
        (token_number, user_id, service)
    )

    conn.commit()
    conn.close()

    return redirect(url_for("token_page", token=token_number))


@app.route("/token/<token>")
def token_page(token):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        """SELECT tokens.*, users.name
        FROM tokens
        JOIN users ON tokens.user_id = users.id
        WHERE tokens.token_number = ?""",
        (token,)
    )

    booking = cursor.fetchone()

    if booking is None:
        conn.close()
        return "Token Not Found", 404

    cursor.execute(
        """SELECT COUNT(*) FROM tokens
        WHERE id < ? AND status IN ('Waiting', 'Serving')""",
        (booking["id"],)
    )

    people_ahead = cursor.fetchone()[0]

    cursor.execute(
        """SELECT token_number FROM tokens
        WHERE status='Serving'
        ORDER BY id ASC LIMIT 1"""
    )

    current = cursor.fetchone()
    current_serving = current["token_number"] if current else "Not Started"

    conn.close()

    return render_template(
        "token.html",
        booking=booking,
        people_ahead=people_ahead,
        current_serving=current_serving
    )


@app.route("/queue-status/<token>")
def queue_status(token):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT id, status FROM tokens WHERE token_number = ?",
        (token,)
    )

    booking = cursor.fetchone()

    if booking is None:
        conn.close()
        return {"error": "Token Not Found"}, 404

    cursor.execute(
        """SELECT COUNT(*) FROM tokens
        WHERE id < ? AND status IN ('Waiting', 'Serving')""",
        (booking["id"],)
    )

    people_ahead = cursor.fetchone()[0]

    cursor.execute(
        """SELECT token_number FROM tokens
        WHERE status='Serving'
        ORDER BY id ASC LIMIT 1"""
    )

    current = cursor.fetchone()
    current_serving = current["token_number"] if current else "Not Started"

    conn.close()

    return {
        "status": booking["status"],
        "people_ahead": people_ahead,
        "current_serving": current_serving
    }


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("admin_logged_in"):
        return redirect(url_for("admin"))

    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")

        if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
            session.clear()
            session["admin_logged_in"] = True
            return redirect(url_for("admin"))

        return render_template(
            "login.html",
            error="Invalid username or password!"
        )

    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/admin")
@login_required
def admin():
    conn = get_db_connection()
    cursor = conn.cursor()

    search = request.args.get("search", "").strip()
    status_filter = request.args.get("status", "All")

    cursor.execute("SELECT COUNT(*) FROM tokens")
    total = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM tokens WHERE status='Waiting'")
    waiting = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM tokens WHERE status='Serving'")
    serving = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM tokens WHERE status='Completed'")
    completed = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM tokens WHERE status='Cancelled'")
    cancelled = cursor.fetchone()[0]

    cursor.execute(
        """SELECT COUNT(*) FROM tokens
        WHERE DATE(created_at, 'localtime') = DATE('now', 'localtime')"""
    )
    today = cursor.fetchone()[0]

    query = """
        SELECT tokens.*, users.name, users.mobile
        FROM tokens
        JOIN users ON tokens.user_id = users.id
        WHERE (
            users.name LIKE ?
            OR users.mobile LIKE ?
            OR tokens.token_number LIKE ?
            OR tokens.service LIKE ?
        )
    """

    params = [f"%{search}%"] * 4

    if status_filter in ("Waiting", "Serving", "Completed", "Cancelled"):
        query += " AND tokens.status = ?"
        params.append(status_filter)

    query += " ORDER BY tokens.id DESC"

    cursor.execute(query, params)
    bookings = cursor.fetchall()

    cursor.execute(
        """SELECT service, COUNT(*) AS total
        FROM tokens
        GROUP BY service
        ORDER BY total DESC"""
    )
    service_stats = cursor.fetchall()

    conn.close()

    return render_template(
        "dashboard.html",
        total=total,
        waiting=waiting,
        serving=serving,
        completed=completed,
        cancelled=cancelled,
        today=today,
        bookings=bookings,
        search=search,
        status_filter=status_filter,
        service_stats=service_stats
    )


@app.route("/admin/call-next/<int:token_id>", methods=["POST"])
@login_required
def call_next(token_id):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT id FROM tokens WHERE status='Serving' LIMIT 1")
    current = cursor.fetchone()

    if current is None:
        cursor.execute(
            """UPDATE tokens SET status='Serving'
            WHERE id = ? AND status='Waiting'""",
            (token_id,)
        )

    conn.commit()
    conn.close()

    return redirect(url_for("admin"))


@app.route("/admin/complete/<int:token_id>", methods=["POST"])
@login_required
def complete_token(token_id):
    conn = get_db_connection()

    conn.execute(
        """UPDATE tokens SET status='Completed'
        WHERE id=? AND status='Serving'""",
        (token_id,)
    )

    conn.commit()
    conn.close()

    return redirect(url_for("admin"))


@app.route("/admin/cancel/<int:token_id>", methods=["POST"])
@login_required
def cancel_token(token_id):
    conn = get_db_connection()

    conn.execute(
        """UPDATE tokens SET status='Cancelled'
        WHERE id=? AND status='Waiting'""",
        (token_id,)
    )

    conn.commit()
    conn.close()

    return redirect(url_for("admin"))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)