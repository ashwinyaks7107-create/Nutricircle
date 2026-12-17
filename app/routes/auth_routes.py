from functools import wraps

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from app.db import execute, fetch_one

auth_bp = Blueprint("auth", __name__)


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)
    return wrapped


def role_required(*allowed_roles):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if session.get("role_name") not in allowed_roles:
                flash("You do not have permission to view that page.", "danger")
                return redirect(url_for("user.dashboard"))
            return view(*args, **kwargs)
        return wrapped
    return decorator


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        role_name = request.form.get("role_name", "Citizen")

        if len(full_name) < 2:
            flash("Enter your full name.", "danger")
        elif "@" not in email or "." not in email:
            flash("Enter a valid email address.", "danger")
        elif len(password) < 8:
            flash("Password must contain at least 8 characters.", "danger")
        elif role_name not in ("Citizen", "Homemaker"):
            flash("Select a valid account type.", "danger")
        elif fetch_one("SELECT user_id FROM users WHERE email=%s", (email,)):
            flash("An account already exists for this email.", "danger")
        else:
            role = fetch_one("SELECT role_id FROM roles WHERE role_name=%s", (role_name,))
            execute(
                "INSERT INTO users (role_id, full_name, email, password_hash) VALUES (%s, %s, %s, %s)",
                (role["role_id"], full_name, email, generate_password_hash(password)),
            )
            flash("Registration complete. Please log in.", "success")
            return redirect(url_for("auth.login"))

    return render_template("auth/register.html")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = fetch_one(
            """
            SELECT u.user_id, u.full_name, u.email, u.password_hash, u.is_active,
                   r.role_name
            FROM users u
            JOIN roles r ON r.role_id=u.role_id
            WHERE u.email=%s
            """,
            (email,),
        )
        if not user or not user["is_active"] or not check_password_hash(user["password_hash"], password):
            flash("Invalid email or password.", "danger")
        else:
            session.clear()
            session["user_id"] = user["user_id"]
            session["full_name"] = user["full_name"]
            session["role_name"] = user["role_name"]
            flash("Welcome back.", "success")
            if user["role_name"] == "Admin":
                return redirect(url_for("admin.dashboard"))
            if user["role_name"] == "Homemaker":
                return redirect(url_for("user.homemaker_dashboard"))
            return redirect(url_for("user.dashboard"))

    return render_template("auth/login.html")


@auth_bp.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("home"))
