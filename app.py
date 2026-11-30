
import os
import sqlite3
from pathlib import Path

from flask import Flask, render_template, request, redirect, url_for, session, flash

app = Flask(__name__)
BASE_DIR = Path(__file__).resolve().parent
DATABASE_PATH = os.environ.get("DATABASE_PATH", str(BASE_DIR / "library.db"))
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-before-public-deployment")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"


# DATABASE CONNECTION

def get_db_connection():
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn


# CREATE DATABASE TABLES

def create_tables():

    conn = get_db_connection()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS books (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            author TEXT NOT NULL,
            category TEXT,
            quantity INTEGER NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE,
            department TEXT
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS issued_books (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            book_id INTEGER,
            student_id INTEGER,
            issue_date TEXT,
            return_date TEXT,
            status TEXT DEFAULT 'Issued',
            FOREIGN KEY (book_id) REFERENCES books(id),
            FOREIGN KEY (student_id) REFERENCES students(id)
        )
    """)

        # ADD FINE PAYMENT STATUS

    columns = [
        row["name"]
        for row in conn.execute("PRAGMA table_info(issued_books)").fetchall()
    ]

    if "payment_status" not in columns:
        conn.execute("""
            ALTER TABLE issued_books
            ADD COLUMN payment_status TEXT DEFAULT 'Unpaid'
        """)

        # ADD FINE MANAGEMENT COLUMNS

    columns = [
        row["name"]
        for row in conn.execute("PRAGMA table_info(issued_books)").fetchall()
    ]

    if "due_date" not in columns:
        conn.execute(
            "ALTER TABLE issued_books ADD COLUMN due_date TEXT"
        )

    if "fine_amount" not in columns:
        conn.execute(
            "ALTER TABLE issued_books ADD COLUMN fine_amount REAL DEFAULT 0"
        )

    # SET DUE DATES FOR EXISTING RECORDS

    conn.execute("""
        UPDATE issued_books
        SET due_date = DATE(issue_date, '+14 days')
        WHERE due_date IS NULL AND issue_date IS NOT NULL
    """)

    conn.commit()
    conn.close()


# ADMIN LOGIN

@app.route("/", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        username = request.form["username"]
        password = request.form["password"]

        admin_username = os.environ.get("ADMIN_USERNAME", "admin")
        admin_password = os.environ.get("ADMIN_PASSWORD", "admin123")

        if username == admin_username and password == admin_password:

            session["admin"] = username

            return redirect(url_for("dashboard"))

        return render_template(
            "login.html",
            error="Invalid username or password!"
        )

    return render_template("login.html")


# DASHBOARD WITH DYNAMIC STATISTICS

@app.route("/dashboard")
def dashboard():

    if "admin" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()

    # AVAILABLE BOOKS
    available_books = conn.execute(
        "SELECT COALESCE(SUM(quantity), 0) FROM books"
    ).fetchone()[0]

    # CURRENTLY ISSUED BOOKS
    issued_books = conn.execute(
        "SELECT COUNT(*) FROM issued_books WHERE status = 'Issued'"
    ).fetchone()[0]

    # TOTAL BOOKS
    total_books = available_books + issued_books

    # TOTAL STUDENTS
    total_students = conn.execute(
        "SELECT COUNT(*) FROM students"
    ).fetchone()[0]

    # RECENT LIBRARY ACTIVITY
    recent_activities = conn.execute("""
        SELECT
            b.title AS book_name,
            s.name AS student_name,
            'Issued' AS activity,
            ib.issue_date AS activity_date
        FROM issued_books ib
        JOIN books b ON ib.book_id = b.id
        JOIN students s ON ib.student_id = s.id

        UNION ALL

        SELECT
            b.title AS book_name,
            s.name AS student_name,
            'Returned' AS activity,
            ib.return_date AS activity_date
        FROM issued_books ib
        JOIN books b ON ib.book_id = b.id
        JOIN students s ON ib.student_id = s.id
        WHERE ib.status = 'Returned'
        AND ib.return_date IS NOT NULL

        ORDER BY activity_date DESC
        LIMIT 10
    """).fetchall()

    conn.close()

    return render_template(
        "dashboard.html",
        total_books=total_books,
        total_students=total_students,
        issued_books=issued_books,
        available_books=available_books,
        recent_activities=recent_activities
    )


# VIEW BOOKS

@app.route("/books")
def books():

    if "admin" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()

    all_books = conn.execute(
        "SELECT * FROM books ORDER BY id DESC"
    ).fetchall()

    conn.close()

    return render_template("books.html", books=all_books)


# ADD BOOK

@app.route("/add_book", methods=["POST"])
def add_book():

    if "admin" not in session:
        return redirect(url_for("login"))

    title = request.form["title"].strip()
    author = request.form["author"].strip()
    category = request.form["category"].strip()
    quantity = int(request.form["quantity"])

    if not title or not author or not category or quantity < 1:
        flash("Please enter valid book details and a quantity of at least 1.", "warning")
        return redirect(url_for("books"))

    conn = get_db_connection()

    conn.execute("""
        INSERT INTO books (title, author, category, quantity)
        VALUES (?, ?, ?, ?)
    """, (title, author, category, quantity))

    conn.commit()
    conn.close()

    flash("Book added successfully!", "success")
    return redirect(url_for("books"))


# DELETE BOOK

@app.route("/delete_book/<int:book_id>", methods=["POST"])
def delete_book(book_id):

    if "admin" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()

    result = conn.execute(
        "DELETE FROM books WHERE id = ?",
        (book_id,)
    )

    conn.commit()
    conn.close()

    if result.rowcount > 0:
        flash("Book deleted successfully!", "success")
    else:
        flash("Book was not found.", "error")

    return redirect(url_for("books"))


# VIEW STUDENTS

@app.route("/students")
def students():

    if "admin" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()

    all_students = conn.execute(
        "SELECT * FROM students ORDER BY id DESC"
    ).fetchall()

    conn.close()

    return render_template("students.html", students=all_students)


# ADD STUDENT

@app.route("/add_student", methods=["POST"])
def add_student():

    if "admin" not in session:
        return redirect(url_for("login"))

    name = request.form["name"].strip()
    email = request.form["email"].strip()
    department = request.form["department"].strip()

    if not name or not email or not department:
        flash("Please fill in all student details.", "warning")
        return redirect(url_for("students"))

    conn = get_db_connection()

    try:

        conn.execute("""
            INSERT INTO students (name, email, department)
            VALUES (?, ?, ?)
        """, (name, email, department))

        conn.commit()

    except sqlite3.IntegrityError:

        conn.close()
        flash("This email is already registered!", "error")
        return redirect(url_for("students"))

    conn.close()

    flash("Student registered successfully!", "success")
    return redirect(url_for("students"))


# DELETE STUDENT

@app.route("/delete_student/<int:student_id>", methods=["POST"])
def delete_student(student_id):

    if "admin" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()

    result = conn.execute(
        "DELETE FROM students WHERE id = ?",
        (student_id,)
    )

    conn.commit()
    conn.close()

    if result.rowcount > 0:
        flash("Student deleted successfully!", "success")
    else:
        flash("Student was not found.", "error")

    return redirect(url_for("students"))


# ISSUE BOOKS PAGE

@app.route("/issue_books")
def issue_books():

    if "admin" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()

    all_students = conn.execute(
        "SELECT * FROM students ORDER BY name"
    ).fetchall()

    all_books = conn.execute(
        "SELECT * FROM books ORDER BY title"
    ).fetchall()

    conn.close()

    return render_template(
        "issue_books.html",
        students=all_students,
        books=all_books
    )


# ISSUE A BOOK

@app.route("/issue_book", methods=["POST"])
def issue_book():

    if "admin" not in session:
        return redirect(url_for("login"))

    student_id = request.form["student_id"]
    book_id = request.form["book_id"]
    issue_date = request.form["issue_date"]

    conn = get_db_connection()

    try:

        # CHECK BOOK AVAILABILITY
        book = conn.execute(
            "SELECT quantity FROM books WHERE id = ?",
            (book_id,)
        ).fetchone()

        # CHECK STUDENT
        student = conn.execute(
            "SELECT id FROM students WHERE id = ?",
            (student_id,)
        ).fetchone()

        if not book or not student or book["quantity"] <= 0:
            conn.close()
            flash("Cannot issue this book. Check the student and book availability.", "error")
            return redirect(url_for("issue_books"))
        # SAVE ISSUE RECORD WITH DUE DATE

        conn.execute("""
            INSERT INTO issued_books
            (book_id, student_id, issue_date, due_date, status, fine_amount)
            VALUES (?, ?, ?, DATE(?, '+14 days'), 'Issued', 0)
        """, (book_id, student_id, issue_date, issue_date))

        # REDUCE BOOK QUANTITY
        conn.execute("""
            UPDATE books
            SET quantity = quantity - 1
            WHERE id = ?
        """, (book_id,))

        conn.commit()

    except Exception:

        conn.rollback()
        conn.close()
        raise

    conn.close()

    flash("Book issued successfully!", "success")
    return redirect(url_for("issue_books"))


# RETURN BOOKS PAGE

@app.route("/return_books")
def return_books():

    if "admin" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()

    issued_books = conn.execute("""
        SELECT
            issued_books.id,
            books.title,
            students.name,
            issued_books.issue_date,
            issued_books.status

        FROM issued_books

        JOIN books ON issued_books.book_id = books.id
        JOIN students ON issued_books.student_id = students.id

        WHERE issued_books.status = 'Issued'
        ORDER BY issued_books.id DESC
    """).fetchall()

    conn.close()

    return render_template(
        "return_books.html",
        issued_books=issued_books
    )


# RETURN A BOOK

@app.route("/return_book/<int:issue_id>", methods=["POST"])
def return_book(issue_id):

    if "admin" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()

    try:

        # FIND THE ISSUED BOOK
        issued = conn.execute("""
            SELECT book_id
            FROM issued_books
            WHERE id = ? AND status = 'Issued'
        """, (issue_id,)).fetchone()

        if issued:

                        # CALCULATE FINE AND UPDATE RETURN STATUS

            conn.execute("""
                UPDATE issued_books
                SET status = 'Returned',
                    return_date = DATE('now'),

                    fine_amount = CASE
                        WHEN DATE('now') > due_date
                        THEN CAST(
                            julianday(DATE('now')) - julianday(due_date)
                            AS INTEGER
                        ) * 5
                        ELSE 0
                    END

                WHERE id = ?
            """, (issue_id,))

            # INCREASE BOOK QUANTITY
            conn.execute("""
                UPDATE books
                SET quantity = quantity + 1
                WHERE id = ?
            """, (issued["book_id"],))

            conn.commit()

        else:
            conn.close()
            flash("This book was not found or has already been returned.", "warning")
            return redirect(url_for("return_books"))

    except Exception:

        conn.rollback()
        conn.close()
        raise

    conn.close()

    flash("Book returned successfully!", "success")
    return redirect(url_for("return_books"))


# MARK FINE AS PAID

@app.route("/mark_fine_paid/<int:issue_id>", methods=["POST"])
def mark_fine_paid(issue_id):

    if "admin" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()

    fine = conn.execute("""
        SELECT fine_amount, payment_status
        FROM issued_books
        WHERE id = ?
    """, (issue_id,)).fetchone()

    if not fine or fine["fine_amount"] <= 0:
        flash("Fine record not found.", "error")

    elif fine["payment_status"] == "Paid":
        flash("This fine has already been paid.", "warning")

    else:
        conn.execute("""
            UPDATE issued_books
            SET payment_status = 'Paid'
            WHERE id = ?
        """, (issue_id,))

        conn.commit()

        flash("Fine payment marked as successful!", "success")

    conn.close()

    return redirect(url_for("fines"))

# FINE MANAGEMENT PAGE

@app.route("/fines")
def fines():

    if "admin" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()

    # GET STUDENTS' FINE RECORDS
    fine_records = conn.execute("""
        SELECT
            issued_books.id,
            books.title AS book_name,
            students.name AS student_name,
            students.email,
            issued_books.issue_date,
            issued_books.due_date,
            issued_books.return_date,
            issued_books.fine_amount,
            issued_books.payment_status

        FROM issued_books

        JOIN books ON issued_books.book_id = books.id
        JOIN students ON issued_books.student_id = students.id

        WHERE issued_books.fine_amount > 0

        ORDER BY issued_books.id DESC
    """).fetchall()

    # CALCULATE TOTAL FINES
    total_fines = conn.execute("""
        SELECT COALESCE(SUM(fine_amount), 0)
        FROM issued_books
    """).fetchone()[0]

    conn.close()

    return render_template(
        "fines.html",
        fine_records=fine_records,
        total_fines=total_fines
    )



# ADMIN LOGOUT

@app.route("/logout")
def logout():

    session.pop("admin", None)

    return redirect(url_for("login"))


# RUN APPLICATION

# Initialize tables when the app starts, including under Gunicorn on Render.
create_tables()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
