
import os
import re
import secrets
import string
import hashlib
from io import BytesIO
from datetime import datetime, timedelta
from functools import wraps

import mysql.connector
from mysql.connector import Error

from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash, send_file
)

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

from flask_mail import Mail, Message
from dotenv import load_dotenv
from openpyxl import Workbook


# ==================================================
# LOAD ENVIRONMENT VARIABLES
# ==================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))


# ==================================================
# FLASK CONFIGURATION
# ==================================================

app = Flask(
    __name__,
    template_folder=os.path.join(BASE_DIR, "templates"),
    static_folder=os.path.join(BASE_DIR, "static")
)

app.secret_key = os.getenv("FLASK_SECRET_KEY")

if not app.secret_key:
    raise RuntimeError("FLASK_SECRET_KEY is missing")

app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = (
    os.getenv("COOKIE_SECURE", "false").lower() == "true"
)


# ==================================================
# GMAIL SMTP CONFIGURATION
# ==================================================

app.config["MAIL_SERVER"] = "smtp.gmail.com"
app.config["MAIL_PORT"] = 587
app.config["MAIL_USE_TLS"] = True
app.config["MAIL_USE_SSL"] = False

app.config["MAIL_USERNAME"] = os.getenv(
    "MAIL_USERNAME", ""
).strip()

app.config["MAIL_PASSWORD"] = os.getenv(
    "MAIL_PASSWORD", ""
).replace(" ", "")

app.config["MAIL_DEFAULT_SENDER"] = (
    app.config["MAIL_USERNAME"] or None
)

app.config["MAIL_DEBUG"] = False
app.config["MAIL_TIMEOUT"] = 10

mail = Mail(app)

ADMIN_EMAIL = os.getenv(
    "ADMIN_EMAIL", ""
).strip().lower()


# ==================================================
# MYSQL CONFIGURATION - AIVEN
# ==================================================

DB_CONFIG = {
    "host": os.getenv("DB_HOST"),
    "port": int(os.getenv("DB_PORT", "10499")),
    "user": os.getenv("DB_USER"),
    "password": os.getenv("DB_PASSWORD"),
    "database": os.getenv("DB_NAME", "defaultdb"),
    "ssl_disabled": False,
    "connection_timeout": 20
}


def get_connection():
    return mysql.connector.connect(**DB_CONFIG)


# ==================================================
# EMAIL FUNCTION
# ==================================================

def send_email(to_email, subject, body):

    import smtplib

    username = app.config["MAIL_USERNAME"]
    password = app.config["MAIL_PASSWORD"]

    if not username or not password or not to_email:
        print("SMTP ERROR: Email configuration missing.")
        return False

    try:
        message = Message(
            subject=subject,
            recipients=[to_email],
            sender=username,
            body=body
        )

        with smtplib.SMTP(
            app.config["MAIL_SERVER"],
            app.config["MAIL_PORT"],
            timeout=10
        ) as server:

            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(username, password)

            server.send_message(message)

        print("Email sent successfully to:", to_email)
        return True

    except Exception as error:
        print("GMAIL SMTP ERROR:", repr(error))
        return False

# ==================================================
# VALIDATION
# ==================================================

def valid_password(password):

    pattern = (
        r"^(?=.*[A-Z])"
        r"(?=.*[a-z])"
        r"(?=.*\d)"
        r"(?=.*[@$!%*?&])"
        r"[A-Za-z\d@$!%*?&]{8,}$"
    )

    return bool(re.fullmatch(pattern, password))


def valid_phone(phone):
    return bool(re.fullmatch(r"[0-9]{10}", phone))


def valid_email(email):

    return bool(
        re.fullmatch(
            r"[^@\s]+@[^@\s]+\.[^@\s]+",
            email
        )
    )


def generate_temporary_password():

    characters = (
        string.ascii_uppercase
        + string.ascii_lowercase
        + string.digits
        + "@$!%*?&"
    )

    while True:
        password = "".join(
            secrets.choice(characters)
            for _ in range(14)
        )

        if valid_password(password):
            return password


# ==================================================
# DATABASE INITIALIZATION - AIVEN
# ==================================================

def initialize_database():

    connection = None
    cursor = None

    try:

        # Connect directly to Aiven defaultdb.
        # Do not try to create another database.

        connection = get_connection()
        cursor = connection.cursor()

        # USERS TABLE

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INT AUTO_INCREMENT PRIMARY KEY,
                name VARCHAR(100) NOT NULL,
                email VARCHAR(150) NOT NULL UNIQUE,
                password VARCHAR(255) NOT NULL,
                role ENUM('admin', 'employee') NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # EMPLOYEES TABLE

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS employees (
                id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT UNIQUE,
                name VARCHAR(100) NOT NULL,
                email VARCHAR(150) NOT NULL UNIQUE,
                phone VARCHAR(10),
                department VARCHAR(100),
                designation VARCHAR(100),
                joining_date DATE,
                FOREIGN KEY (user_id)
                    REFERENCES users(id)
                    ON DELETE CASCADE
            )
        """)

        # PASSWORD RESET TOKENS TABLE

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS password_reset_tokens (
                id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT NOT NULL,
                token_hash CHAR(64) NOT NULL UNIQUE,
                expires_at DATETIME NOT NULL,
                used_at DATETIME NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id)
                    REFERENCES users(id)
                    ON DELETE CASCADE
            )
        """)

        connection.commit()

        # INITIAL ADMIN CONFIGURATION

        admin_login_email = os.getenv(
            "ADMIN_LOGIN_EMAIL", ""
        ).strip().lower()

        admin_initial_password = os.getenv(
            "ADMIN_INITIAL_PASSWORD", ""
        )

        if admin_login_email and admin_initial_password:

            if not valid_email(admin_login_email):
                raise RuntimeError("Invalid ADMIN_LOGIN_EMAIL")

            if not valid_password(admin_initial_password):
                raise RuntimeError(
                    "ADMIN_INITIAL_PASSWORD must contain at least "
                    "8 characters, uppercase, lowercase, number "
                    "and special character."
                )

            cursor.execute("""
                SELECT id FROM users WHERE email = %s
            """, (admin_login_email,))

            if cursor.fetchone() is None:

                cursor.execute("""
                    INSERT INTO users (
                        name, email, password, role
                    )
                    VALUES (%s, %s, %s, 'admin')
                """, (
                    "System Administrator",
                    admin_login_email,
                    generate_password_hash(
                        admin_initial_password
                    )
                ))

                connection.commit()

                print("Initial administrator account created.")

        print("EMS AIVEN DATABASE INITIALIZED SUCCESSFULLY")

    except Error as error:

        if connection:
            connection.rollback()

        print("DATABASE INITIALIZATION ERROR:", repr(error))
        raise

    finally:

        if cursor:
            cursor.close()

        if connection:
            connection.close()


# ==================================================
# LOGIN DECORATORS
# ==================================================

def login_required(function):

    @wraps(function)
    def wrapper(*args, **kwargs):

        if "user_id" not in session:
            return redirect(
                url_for("login", role="employee")
            )

        return function(*args, **kwargs)

    return wrapper


def admin_required(function):

    @wraps(function)
    def wrapper(*args, **kwargs):

        if "user_id" not in session:
            return redirect(
                url_for("login", role="admin")
            )

        if session.get("role") != "admin":
            flash("Admin access required.", "error")
            return redirect(url_for("home"))

        return function(*args, **kwargs)

    return wrapper


# ==================================================
# HOME / INDEX
# ==================================================

@app.route("/")
def index():

    if "user_id" in session:

        if session.get("role") == "admin":
            return redirect(url_for("admin"))

        return redirect(url_for("home"))

    return redirect(
        url_for("login", role="employee")
    )


# ==================================================
# LOGIN
# ==================================================

@app.route("/login/<role>", methods=["GET", "POST"])
def login(role):

    if role not in ("admin", "employee"):
        return redirect(
            url_for("login", role="employee")
        )

    if request.method == "POST":

        email = request.form.get(
            "email", ""
        ).strip().lower()

        password = request.form.get("password", "")

        connection = None
        cursor = None

        try:

            connection = get_connection()
            cursor = connection.cursor(dictionary=True)

            cursor.execute("""
                SELECT *
                FROM users
                WHERE email = %s
            """, (email,))

            user = cursor.fetchone()

        except Error as error:

            print("LOGIN DATABASE ERROR:", repr(error))
            flash("Database connection error.", "error")

            return render_template(
                "login.html",
                role=role
            )

        finally:

            if cursor:
                cursor.close()

            if connection:
                connection.close()

        if (
            user
            and user["role"] == role
            and check_password_hash(
                user["password"], password
            )
        ):

            session.clear()

            session["user_id"] = user["id"]
            session["name"] = user["name"]
            session["email"] = user["email"]
            session["role"] = user["role"]

            if role == "admin":
                return redirect(url_for("admin"))

            return redirect(url_for("home"))

        flash("Invalid email or password.", "error")

    return render_template("login.html", role=role)


# ==================================================
# EMPLOYEE REGISTRATION
# ==================================================

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get(
            "confirm_password", ""
        )
        phone = request.form.get("phone", "").strip()
        department = request.form.get(
            "department", ""
        ).strip()
        designation = request.form.get(
            "designation", ""
        ).strip()
        joining_date = request.form.get("joining_date", "")

        if not all([
            name, email, password, confirm_password,
            phone, department, designation, joining_date
        ]):
            flash("Please fill in all fields.", "error")
            return redirect(url_for("register"))

        if not valid_email(email):
            flash("Enter a valid email address.", "error")
            return redirect(url_for("register"))

        if password != confirm_password:
            flash("Passwords do not match.", "error")
            return redirect(url_for("register"))

        if not valid_password(password):
            flash(
                "Password must contain at least 8 characters, "
                "uppercase, lowercase, number and special character.",
                "error"
            )
            return redirect(url_for("register"))

        if not valid_phone(phone):
            flash(
                "Enter a valid 10-digit mobile number.",
                "error"
            )
            return redirect(url_for("register"))

        try:
            joining_date = datetime.strptime(
                joining_date, "%Y-%m-%d"
            ).date()

        except ValueError:
            flash("Enter a valid joining date.", "error")
            return redirect(url_for("register"))

        connection = None
        cursor = None

        try:

            connection = get_connection()
            cursor = connection.cursor()

            cursor.execute("""
                INSERT INTO users (
                    name, email, password, role
                )
                VALUES (%s, %s, %s, 'employee')
            """, (
                name,
                email,
                generate_password_hash(password)
            ))

            user_id = cursor.lastrowid

            cursor.execute("""
                INSERT INTO employees (
                    user_id, name, email, phone,
                    department, designation, joining_date
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, (
                user_id,
                name,
                email,
                phone,
                department,
                designation,
                joining_date
            ))

            connection.commit()

        except Error as error:

            if connection:
                connection.rollback()

            print("REGISTRATION DATABASE ERROR:", repr(error))

            if error.errno == 1062:
                flash(
                    "This email is already registered.",
                    "error"
                )
            else:
                flash(
                    "Registration failed. Please try again.",
                    "error"
                )

            return redirect(url_for("register"))

        finally:

            if cursor:
                cursor.close()

            if connection:
                connection.close()

        # EMPLOYEE WELCOME EMAIL

        employee_email_sent = send_email(
            email,
            "Welcome to Employee Management System",
            f"""Hello {name},

Welcome to our Employee Management System!

Your employee account has been successfully registered.

Login email: {email}

You can now log in to your employee dashboard.

Thank you,
EMS Administration
"""
        )

        # ADMIN NOTIFICATION EMAIL

        if ADMIN_EMAIL:

            send_email(
                ADMIN_EMAIL,
                "New Employee Registration",
                f"""Hello Admin,

A new employee has registered.

Name: {name}
Email: {email}
Phone: {phone}
Department: {department}
Designation: {designation}

Please check your EMS admin dashboard.

Regards,
Employee Management System
"""
            )

        if employee_email_sent:
            flash(
                "Registration successful! Welcome email sent. Please login.",
                "success"
            )
        else:
            flash(
                "Registration successful, but welcome email could not be sent.",
                "warning"
            )

        return redirect(
            url_for("login", role="employee")
        )

    return render_template("register.html")


# ==================================================
# EMPLOYEE HOME
# ==================================================

@app.route("/home")
@login_required
def home():

    if session.get("role") == "admin":
        return redirect(url_for("admin"))

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:

        cursor.execute("""
            SELECT *
            FROM employees
            WHERE user_id = %s
        """, (session["user_id"],))

        employee = cursor.fetchone()

    finally:
        cursor.close()
        connection.close()

    return render_template(
        "home.html",
        employee=employee
    )


# ==================================================
# ADMIN DASHBOARD
# ==================================================

@app.route("/admin")
@admin_required
def admin():

    search = request.args.get(
        "search", ""
    ).strip()

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:

        if search:

            cursor.execute("""
                SELECT *
                FROM employees
                WHERE name LIKE %s
                   OR department LIKE %s
                ORDER BY id ASC
            """, (
                f"%{search}%",
                f"%{search}%"
            ))

        else:

            cursor.execute("""
                SELECT *
                FROM employees
                ORDER BY id ASC
            """)

        employees = cursor.fetchall()

        cursor.execute("""
            SELECT COUNT(*) AS total
            FROM employees
        """)

        total_employees = cursor.fetchone()["total"]

        cursor.execute("""
            SELECT COUNT(DISTINCT department) AS total
            FROM employees
            WHERE department IS NOT NULL
              AND department != ''
        """)

        total_departments = cursor.fetchone()["total"]

    finally:
        cursor.close()
        connection.close()

    return render_template(
        "admin.html",
        employees=employees,
        total_employees=total_employees,
        total_departments=total_departments,
        search=search
    )


# ==================================================
# ADD EMPLOYEE BY ADMIN
# ==================================================

@app.route("/add_employee", methods=["POST"])
@admin_required
def add_employee():

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    phone = request.form.get("phone", "").strip()
    department = request.form.get(
        "department", ""
    ).strip()
    designation = request.form.get(
        "designation", ""
    ).strip()
    joining_date = request.form.get("joining_date", "")

    if not all([
        name, email, phone,
        department, designation, joining_date
    ]):
        flash("Please complete all employee fields.", "error")
        return redirect(url_for("admin"))

    if not valid_email(email):
        flash("Enter a valid email address.", "error")
        return redirect(url_for("admin"))

    if not valid_phone(phone):
        flash("Enter a valid 10-digit phone number.", "error")
        return redirect(url_for("admin"))

    try:
        joining_date = datetime.strptime(
            joining_date, "%Y-%m-%d"
        ).date()

    except ValueError:
        flash("Enter a valid joining date.", "error")
        return redirect(url_for("admin"))

    temporary_password = generate_temporary_password()

    connection = None
    cursor = None

    try:

        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute("""
            INSERT INTO users (
                name, email, password, role
            )
            VALUES (%s, %s, %s, 'employee')
        """, (
            name,
            email,
            generate_password_hash(temporary_password)
        ))

        user_id = cursor.lastrowid

        cursor.execute("""
            INSERT INTO employees (
                user_id, name, email, phone,
                department, designation, joining_date
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (
            user_id,
            name,
            email,
            phone,
            department,
            designation,
            joining_date
        ))

        connection.commit()

    except Error as error:

        if connection:
            connection.rollback()

        print("ADD EMPLOYEE ERROR:", repr(error))

        if error.errno == 1062:
            flash("This email is already registered.", "error")
        else:
            flash("Could not add employee.", "error")

        return redirect(url_for("admin"))

    finally:

        if cursor:
            cursor.close()

        if connection:
            connection.close()

    email_sent = send_email(
        email,
        "Your EMS Employee Account",
        f"""Hello {name},

Your employee account has been created.

Login email: {email}

Temporary password: {temporary_password}

Please log in and change your password as soon as possible.

Regards,
EMS Administration
"""
    )

    if email_sent:
        flash(
            "Employee added successfully. Temporary password sent by email.",
            "success"
        )
    else:
        flash(
            "Employee added, but email could not be sent. "
            "Contact the administrator to arrange account access.",
            "warning"
        )

    return redirect(url_for("admin"))


# ==================================================
# EDIT EMPLOYEE
# ==================================================

@app.route("/edit_employee/<int:id>", methods=["GET", "POST"])
@admin_required
def edit_employee(id):

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:

        cursor.execute("""
            SELECT *
            FROM employees
            WHERE id = %s
        """, (id,))

        employee = cursor.fetchone()

        if not employee:
            flash("Employee not found.", "error")
            return redirect(url_for("admin"))

        if request.method == "POST":

            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip().lower()
            phone = request.form.get("phone", "").strip()
            department = request.form.get(
                "department", ""
            ).strip()
            designation = request.form.get(
                "designation", ""
            ).strip()
            joining_date = request.form.get(
                "joining_date", ""
            )

            if not all([
                name, email, phone,
                department, designation, joining_date
            ]):
                flash("Please fill in all fields.", "error")
                return redirect(
                    url_for("edit_employee", id=id)
                )

            if not valid_email(email):
                flash("Enter a valid email address.", "error")
                return redirect(
                    url_for("edit_employee", id=id)
                )

            if not valid_phone(phone):
                flash("Enter a valid phone number.", "error")
                return redirect(
                    url_for("edit_employee", id=id)
                )

            try:
                joining_date = datetime.strptime(
                    joining_date, "%Y-%m-%d"
                ).date()

            except ValueError:
                flash("Enter a valid joining date.", "error")
                return redirect(
                    url_for("edit_employee", id=id)
                )

            cursor.execute("""
                UPDATE employees
                SET name = %s,
                    email = %s,
                    phone = %s,
                    department = %s,
                    designation = %s,
                    joining_date = %s
                WHERE id = %s
            """, (
                name,
                email,
                phone,
                department,
                designation,
                joining_date,
                id
            ))

            cursor.execute("""
                UPDATE users
                SET name = %s, email = %s
                WHERE id = %s
            """, (
                name,
                email,
                employee["user_id"]
            ))

            connection.commit()

            flash("Employee updated successfully.", "success")
            return redirect(url_for("admin"))

    except Error as error:

        connection.rollback()

        print("EDIT EMPLOYEE ERROR:", repr(error))

        if error.errno == 1062:
            flash("This email is already used.", "error")
        else:
            flash("Could not update employee.", "error")

        return redirect(url_for("admin"))

    finally:
        cursor.close()
        connection.close()

    return render_template(
        "edit_employee.html",
        employee=employee
    )


# ==================================================
# DELETE EMPLOYEE
# ==================================================

@app.route("/delete_employee/<int:id>", methods=["POST"])
@admin_required
def delete_employee(id):

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:

        cursor.execute("""
            SELECT user_id
            FROM employees
            WHERE id = %s
        """, (id,))

        employee = cursor.fetchone()

        if not employee:
            flash("Employee not found.", "error")
            return redirect(url_for("admin"))

        cursor.execute("""
            DELETE FROM users
            WHERE id = %s
        """, (employee["user_id"],))

        connection.commit()

        flash("Employee deleted successfully.", "success")

    except Error as error:

        connection.rollback()

        print("DELETE EMPLOYEE ERROR:", repr(error))
        flash("Could not delete employee.", "error")

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("admin"))


# ==================================================
# EMPLOYEE PROFILE
# ==================================================

@app.route("/profile")
@login_required
def profile():

    if session.get("role") == "admin":
        return redirect(url_for("admin"))

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:

        cursor.execute("""
            SELECT *
            FROM employees
            WHERE user_id = %s
        """, (session["user_id"],))

        employee = cursor.fetchone()

    finally:
        cursor.close()
        connection.close()

    return render_template(
        "employee_profile.html",
        employee=employee
    )


# ==================================================
# FORGOT PASSWORD
# ==================================================

@app.route("/forgot_password", methods=["GET", "POST"])
def forgot_password():

    if request.method == "POST":

        email = request.form.get(
            "email", ""
        ).strip().lower()

        if not valid_email(email):
            flash(
                "If an employee account exists for that email, "
                "a reset link will be sent.",
                "success"
            )
            return redirect(url_for("forgot_password"))

        connection = None
        cursor = None

        try:

            connection = get_connection()
            cursor = connection.cursor(dictionary=True)

            cursor.execute("""
                SELECT id, name, email
                FROM users
                WHERE email = %s
                  AND role = 'employee'
            """, (email,))

            user = cursor.fetchone()

            if user:

                cursor.execute("""
                    UPDATE password_reset_tokens
                    SET used_at = NOW()
                    WHERE user_id = %s
                      AND used_at IS NULL
                """, (user["id"],))

                token = secrets.token_urlsafe(32)

                token_hash = hashlib.sha256(
                    token.encode()
                ).hexdigest()

                expires_at = (
                    datetime.now() + timedelta(minutes=30)
                )

                cursor.execute("""
                    INSERT INTO password_reset_tokens (
                        user_id, token_hash, expires_at
                    )
                    VALUES (%s, %s, %s)
                """, (
                    user["id"],
                    token_hash,
                    expires_at
                ))

                connection.commit()

                reset_link = url_for(
                    "reset_password",
                    token=token,
                    _external=True
                )

                email_sent = send_email(
                    email,
                    "EMS Password Reset",
                    f"""Hello {user['name']},

We received a request to reset your EMS password.

Click the link below to create a new password:

{reset_link}

This link expires in 30 minutes and can only be used once.

If you did not request this, please ignore this email.

Regards,
EMS Administration
"""
                )

                if not email_sent:
                    print("RESET EMAIL DELIVERY FAILED")

        except Error as error:

            if connection:
                connection.rollback()

            print("FORGOT PASSWORD ERROR:", repr(error))

        finally:

            if cursor:
                cursor.close()

            if connection:
                connection.close()

        flash(
            "If an employee account exists for that email, "
            "a password reset link has been sent.",
            "success"
        )

        return redirect(url_for("forgot_password"))

    return render_template("forgot_password.html")


# ==================================================
# RESET PASSWORD
# ==================================================

@app.route("/reset_password/<token>", methods=["GET", "POST"])
def reset_password(token):

    token_hash = hashlib.sha256(
        token.encode()
    ).hexdigest()

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:

        cursor.execute("""
            SELECT
                password_reset_tokens.id AS token_id,
                password_reset_tokens.user_id,
                users.email
            FROM password_reset_tokens
            INNER JOIN users
                ON users.id = password_reset_tokens.user_id
            WHERE password_reset_tokens.token_hash = %s
              AND password_reset_tokens.used_at IS NULL
              AND password_reset_tokens.expires_at > NOW()
              AND users.role = 'employee'
        """, (token_hash,))

        reset_record = cursor.fetchone()

    finally:
        cursor.close()
        connection.close()

    if not reset_record:

        flash(
            "Invalid, expired or already used reset link. "
            "Please request a new one.",
            "error"
        )

        return redirect(url_for("forgot_password"))

    if request.method == "POST":

        password = request.form.get("password", "")
        confirm_password = request.form.get(
            "confirm_password", ""
        )

        if password != confirm_password:
            flash("Passwords do not match.", "error")
            return redirect(
                url_for("reset_password", token=token)
            )

        if not valid_password(password):
            flash(
                "Password must contain at least 8 characters, "
                "uppercase, lowercase, number and special character.",
                "error"
            )
            return redirect(
                url_for("reset_password", token=token)
            )

        connection = get_connection()
        cursor = connection.cursor()

        try:

            cursor.execute("""
                UPDATE password_reset_tokens
                SET used_at = NOW()
                WHERE id = %s
                  AND used_at IS NULL
                  AND expires_at > NOW()
            """, (reset_record["token_id"],))

            if cursor.rowcount != 1:
                connection.rollback()
                flash(
                    "Reset link expired or already used.",
                    "error"
                )
                return redirect(
                    url_for("forgot_password")
                )

            cursor.execute("""
                UPDATE users
                SET password = %s
                WHERE id = %s
                  AND role = 'employee'
            """, (
                generate_password_hash(password),
                reset_record["user_id"]
            ))

            if cursor.rowcount != 1:
                connection.rollback()
                flash("Could not update password.", "error")
                return redirect(
                    url_for("forgot_password")
                )

            cursor.execute("""
                UPDATE password_reset_tokens
                SET used_at = NOW()
                WHERE user_id = %s
                  AND used_at IS NULL
            """, (reset_record["user_id"],))

            connection.commit()

            flash(
                "Password reset successfully. Please login.",
                "success"
            )

            return redirect(
                url_for("login", role="employee")
            )

        except Error as error:

            connection.rollback()

            print("RESET PASSWORD ERROR:", repr(error))
            flash(
                "Could not reset password. Please try again.",
                "error"
            )

        finally:
            cursor.close()
            connection.close()

        return redirect(
            url_for("forgot_password")
        )

    return render_template("reset_password.html")


# ==================================================
# DOWNLOAD EXCEL
# ==================================================

@app.route("/download_excel")
@admin_required
def download_excel():

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:

        cursor.execute("""
            SELECT
                id, name, email, phone,
                department, designation, joining_date
            FROM employees
            ORDER BY id ASC
        """)

        employees = cursor.fetchall()

    finally:
        cursor.close()
        connection.close()

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Employees"

    sheet.append([
        "Employee ID",
        "Name",
        "Email",
        "Phone",
        "Department",
        "Designation",
        "Joining Date"
    ])

    for employee in employees:

        sheet.append([
            employee["id"],
            employee["name"],
            employee["email"],
            employee["phone"],
            employee["department"],
            employee["designation"],
            str(employee["joining_date"] or "")
        ])

    output = BytesIO()
    workbook.save(output)
    output.seek(0)

    return send_file(
        output,
        as_attachment=True,
        download_name="EMS_Employees.xlsx",
        mimetype=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        )
    )


# ==================================================
# LOGOUT
# ==================================================

@app.route("/logout")
def logout():

    session.clear()

    flash(
        "You have logged out successfully.",
        "success"
    )

    return redirect(
        url_for("login", role="employee")
    )


# ==================================================
# INITIALIZE DATABASE
# ==================================================

# Gunicorn imports this module, so initialization must
# happen outside the __main__ block.

initialize_database()


# ==================================================
# RUN APPLICATION LOCALLY
# ==================================================

if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", 5000)),
        debug=False
    )
