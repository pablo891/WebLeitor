"""Aplicação principal Flask — Sistema Web Leitor de Webnovels."""

from __future__ import annotations

import os
import secrets
from flask import Flask, abort, request, send_from_directory, session
from database import init_app as init_db_app
from routes import register_blueprints


def create_app(test_config: dict | None = None) -> Flask:
    """Factory da aplicação Flask com separação de camadas (RQ06)."""
    app = Flask(__name__, instance_relative_config=True)

    # Na Vercel o disco é somente leitura (exceto /tmp, que é temporário).
    # Por isso banco e uploads vão para /tmp quando rodando lá.
    on_vercel = bool(os.environ.get("VERCEL"))

    if on_vercel:
        database_path = os.path.join("/tmp", "webnovels.db")
        upload_folder = os.path.join("/tmp", "uploads")
        upload_url_prefix = "/media"
    else:
        database_path = os.path.join(app.instance_path, "webnovels.db")
        upload_folder = os.path.join(app.root_path, "static", "uploads")
        upload_url_prefix = "/static/uploads"

    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-secret-webnovels-change-in-production"),
        DATABASE=database_path,
        UPLOAD_FOLDER=upload_folder,
        UPLOAD_URL_PREFIX=upload_url_prefix,
        MAX_CONTENT_LENGTH=5 * 1024 * 1024,  # 5 MB limite para upload de capas
    )

    if test_config is not None:
        app.config.update(test_config)

    if not on_vercel:
        os.makedirs(app.instance_path, exist_ok=True)
    os.makedirs(os.path.dirname(app.config["DATABASE"]), exist_ok=True)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    @app.route("/media/<path:filename>")
    def media(filename):
        """Serve capas enviadas quando o upload não fica em /static (ex.: Vercel)."""
        return send_from_directory(app.config["UPLOAD_FOLDER"], filename)

    # Proteção CSRF simples baseada em sessão (RQ05)
    @app.before_request
    def csrf_protect():
        if "csrf_token" not in session:
            session["csrf_token"] = secrets.token_hex(24)
        if request.method == "POST":
            token = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")
            if not token or not secrets.compare_digest(token, session.get("csrf_token", "")):
                abort(400, description="Token CSRF inválido ou ausente.")

    @app.context_processor
    def inject_globals():
        return {
            "csrf_token": lambda: session.get("csrf_token", ""),
            "current_user": {
                "id": session.get("user_id"),
                "name": session.get("user_name"),
                "email": session.get("user_email"),
                "role": session.get("user_role"),
            }
            if session.get("user_id")
            else None,
        }

    init_db_app(app)
    register_blueprints(app)

    return app


app = create_app()


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
