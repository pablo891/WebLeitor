"""Registro de blueprints e decoradores de controle de acesso (RN01, RN02)."""

from __future__ import annotations

from functools import wraps
from urllib.parse import urlparse
from flask import abort, flash, redirect, request, session, url_for


def is_safe_redirect_url(target: str | None) -> bool:
    """Evita redirecionamentos abertos permitindo apenas caminhos relativos locais."""
    if not target:
        return False
    parsed = urlparse(target)
    return not parsed.scheme and not parsed.netloc and target.startswith("/")


def login_required(view):
    """Exige usuário autenticado (RN02)."""

    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            flash("Faça login para acessar este recurso.", "warning")
            next_url = request.full_path if request.query_string else request.path
            return redirect(url_for("auth.login", next=next_url))
        return view(*args, **kwargs)

    return wrapped


def admin_required(view):
    """Exige usuário autenticado com perfil Administrador (RN01)."""

    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            flash("Faça login como administrador para acessar o painel.", "warning")
            return redirect(url_for("auth.login", next=request.path))
        if session.get("user_role") != "admin":
            abort(403, description="Acesso restrito a administradores.")
        return view(*args, **kwargs)

    return wrapped


def register_blueprints(app) -> None:
    """Registra todos os blueprints na aplicação Flask."""
    from routes.admin import admin_bp
    from routes.auth import auth_bp
    from routes.catalog import catalog_bp
    from routes.reader import reader_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(catalog_bp)
    app.register_blueprint(reader_bp)
    app.register_blueprint(admin_bp)
