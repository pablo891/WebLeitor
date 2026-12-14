"""Rotas de autenticação: cadastro, login e logout (RF08, RN01, RQ05)."""

from __future__ import annotations

import secrets
import sqlite3
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
from database import get_db
from routes import is_safe_redirect_url

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/cadastro", methods=["GET", "POST"])
def register():
    if session.get("user_id"):
        return redirect(url_for("catalog.index"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        error = None
        if not name or len(name) < 2:
            error = "Informe um nome com pelo menos 2 caracteres."
        elif not email or "@" not in email:
            error = "Informe um e-mail válido."
        elif len(password) < 6:
            error = "A senha deve conter pelo menos 6 caracteres."
        elif password != confirm_password:
            error = "A confirmação de senha não confere."

        if error is None:
            db = get_db()
            try:
                with db:
                    cur = db.execute(
                        "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, ?)",
                        (name, email, generate_password_hash(password), "leitor"),
                    )
                    user_id = cur.lastrowid
            except sqlite3.IntegrityError:
                error = "Já existe uma conta cadastrada com este e-mail."
            else:
                session.clear()
                session["csrf_token"] = secrets.token_hex(24)
                session["user_id"] = user_id
                session["user_name"] = name
                session["user_email"] = email
                session["user_role"] = "leitor"
                flash("Cadastro realizado com sucesso! Bem-vindo(a).", "success")
                return redirect(url_for("catalog.index"))

        flash(error, "danger")
        return render_template("auth/register.html", name=name, email=email)

    return render_template("auth/register.html")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("catalog.index"))

    next_url = request.args.get("next") or request.form.get("next")

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        db = get_db()
        user = db.execute(
            "SELECT id, name, email, password_hash, role FROM users WHERE email = ?",
            (email,),
        ).fetchone()

        if user is None or not check_password_hash(user["password_hash"], password):
            flash("E-mail ou senha incorretos.", "danger")
            return render_template("auth/login.html", email=email, next_url=next_url)

        session.clear()
        session["csrf_token"] = secrets.token_hex(24)
        session["user_id"] = user["id"]
        session["user_name"] = user["name"]
        session["user_email"] = user["email"]
        session["user_role"] = user["role"]

        flash(f"Olá, {user['name']}!", "success")
        if is_safe_redirect_url(next_url):
            return redirect(next_url)
        return redirect(url_for("catalog.index"))

    return render_template("auth/login.html", next_url=next_url)


@auth_bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    session["csrf_token"] = secrets.token_hex(24)
    flash("Você saiu da sua conta.", "info")
    return redirect(url_for("catalog.index"))
