"""Rotas administrativas: painel de resumo, CRUD de obras e capítulos, e backup .db (RF01, RF02, RF10, RN03, RN04, RQ07)."""

from __future__ import annotations

import io
import os
import sqlite3
import tempfile
import uuid
from datetime import date
from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)
from werkzeug.utils import secure_filename
from database import get_db
from routes import admin_required

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")

ALLOWED_COVER_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"}
VALID_STATUSES = ("Em andamento", "Concluída", "Hiato")


def _save_cover_upload(file_storage) -> str | None:
    if not file_storage or not file_storage.filename:
        return None
    filename = secure_filename(file_storage.filename)
    _, ext = os.path.splitext(filename.lower())
    if ext not in ALLOWED_COVER_EXTENSIONS:
        raise ValueError("Formato de imagem inválido. Use PNG, JPG, WEBP, GIF ou SVG.")
    unique_name = f"cover-{uuid.uuid4().hex[:12]}{ext}"
    dest_path = os.path.join(current_app.config["UPLOAD_FOLDER"], unique_name)
    file_storage.save(dest_path)
    prefix = current_app.config.get("UPLOAD_URL_PREFIX", "/static/uploads")
    return f"{prefix}/{unique_name}"


@admin_bp.route("/")
@admin_required
def dashboard():
    """Painel administrativo com estatísticas do acervo e gestão rápida (RF10)."""
    db = get_db()
    stats = {
        "novels": db.execute("SELECT COUNT(*) FROM novels").fetchone()[0],
        "chapters": db.execute("SELECT COUNT(*) FROM chapters").fetchone()[0],
        "users": db.execute("SELECT COUNT(*) FROM users").fetchone()[0],
        "comments": db.execute("SELECT COUNT(*) FROM comments").fetchone()[0],
    }

    novels = db.execute(
        """
        SELECT
            n.*,
            (SELECT COUNT(*) FROM chapters c WHERE c.novel_id = n.id) AS chapter_count
        FROM novels n
        ORDER BY n.created_at DESC, n.id DESC
        """
    ).fetchall()

    return render_template("admin/dashboard.html", stats=stats, novels=novels)


@admin_bp.route("/backup")
@admin_required
def download_backup():
    """Gera e envia cópia consistente do arquivo SQLite (.db) (RQ07)."""
    db = get_db()
    fd, temp_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)

    try:
        backup_conn = sqlite3.connect(temp_path)
        try:
            db.backup(backup_conn)
        finally:
            backup_conn.close()

        with open(temp_path, "rb") as f:
            payload = io.BytesIO(f.read())
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)

    payload.seek(0)
    filename = f"webnovels-backup-{date.today().isoformat()}.db"
    return send_file(
        payload,
        mimetype="application/x-sqlite3",
        as_attachment=True,
        download_name=filename,
    )


# ---------------------------------------------------------------------------
# CRUD DE OBRAS (RF01, RN04)
# ---------------------------------------------------------------------------


@admin_bp.route("/obras/nova", methods=["GET", "POST"])
@admin_required
def create_novel():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        author = request.form.get("author", "").strip()
        synopsis = request.form.get("synopsis", "").strip()
        genres = request.form.get("genres", "").strip()
        status = request.form.get("status", "Em andamento").strip()
        cover_url = request.form.get("cover_url", "").strip()
        cover_file = request.files.get("cover_file")

        error = None
        if not title or not author or not synopsis or not genres:
            error = "Preencha título, autor, gêneros e sinopse."
        elif status not in VALID_STATUSES:
            error = "Status da obra inválido."

        cover_image = cover_url
        if error is None and cover_file and cover_file.filename:
            try:
                cover_image = _save_cover_upload(cover_file) or cover_image
            except ValueError as exc:
                error = str(exc)

        if error is None:
            db = get_db()
            with db:
                cur = db.execute(
                    """
                    INSERT INTO novels (title, author, synopsis, genres, status, cover_image)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (title, author, synopsis, genres, status, cover_image),
                )
                novel_id = cur.lastrowid
            flash(f'Obra "{title}" cadastrada com sucesso!', "success")
            return redirect(url_for("admin.novel_chapters", novel_id=novel_id))

        flash(error, "danger")
        form_data = {
            "title": title,
            "author": author,
            "synopsis": synopsis,
            "genres": genres,
            "status": status,
            "cover_image": cover_url,
        }
        return render_template(
            "admin/novel_form.html",
            novel=form_data,
            statuses=VALID_STATUSES,
            is_edit=False,
        )

    return render_template(
        "admin/novel_form.html",
        novel=None,
        statuses=VALID_STATUSES,
        is_edit=False,
    )


@admin_bp.route("/obras/<int:novel_id>/editar", methods=["GET", "POST"])
@admin_required
def edit_novel(novel_id: int):
    db = get_db()
    novel = db.execute("SELECT * FROM novels WHERE id = ?", (novel_id,)).fetchone()
    if novel is None:
        abort(404)

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        author = request.form.get("author", "").strip()
        synopsis = request.form.get("synopsis", "").strip()
        genres = request.form.get("genres", "").strip()
        status = request.form.get("status", "Em andamento").strip()
        cover_url = request.form.get("cover_url", "").strip()
        cover_file = request.files.get("cover_file")

        error = None
        if not title or not author or not synopsis or not genres:
            error = "Preencha título, autor, gêneros e sinopse."
        elif status not in VALID_STATUSES:
            error = "Status da obra inválido."

        cover_image = cover_url
        if error is None and cover_file and cover_file.filename:
            try:
                cover_image = _save_cover_upload(cover_file) or cover_image
            except ValueError as exc:
                error = str(exc)

        if error is None:
            with db:
                db.execute(
                    """
                    UPDATE novels
                    SET title = ?, author = ?, synopsis = ?, genres = ?, status = ?, cover_image = ?
                    WHERE id = ?
                    """,
                    (title, author, synopsis, genres, status, cover_image, novel_id),
                )
            flash(f'Obra "{title}" atualizada com sucesso!', "success")
            return redirect(url_for("admin.dashboard"))

        flash(error, "danger")
        form_data = {
            "id": novel_id,
            "title": title,
            "author": author,
            "synopsis": synopsis,
            "genres": genres,
            "status": status,
            "cover_image": cover_url,
        }
        return render_template(
            "admin/novel_form.html",
            novel=form_data,
            statuses=VALID_STATUSES,
            is_edit=True,
        )

    return render_template(
        "admin/novel_form.html",
        novel=novel,
        statuses=VALID_STATUSES,
        is_edit=True,
    )


@admin_bp.route("/obras/<int:novel_id>/excluir", methods=["POST"])
@admin_required
def delete_novel(novel_id: int):
    """Exclui obra e remove em cascata capítulos, progresso, favoritos e comentários (RN04)."""
    db = get_db()
    novel = db.execute("SELECT id, title FROM novels WHERE id = ?", (novel_id,)).fetchone()
    if novel is None:
        abort(404)

    with db:
        db.execute("DELETE FROM novels WHERE id = ?", (novel_id,))

    flash(
        f'Obra "{novel["title"]}" e todos os registros vinculados foram excluídos.',
        "info",
    )
    return redirect(url_for("admin.dashboard"))


# ---------------------------------------------------------------------------
# CRUD DE CAPÍTULOS (RF02, RN03)
# ---------------------------------------------------------------------------


@admin_bp.route("/obras/<int:novel_id>/capitulos")
@admin_required
def novel_chapters(novel_id: int):
    db = get_db()
    novel = db.execute("SELECT * FROM novels WHERE id = ?", (novel_id,)).fetchone()
    if novel is None:
        abort(404)

    chapters = db.execute(
        """
        SELECT id, number, title, published_at
        FROM chapters
        WHERE novel_id = ?
        ORDER BY number ASC
        """,
        (novel_id,),
    ).fetchall()

    return render_template("admin/novel_chapters.html", novel=novel, chapters=chapters)


@admin_bp.route("/obras/<int:novel_id>/capitulos/novo", methods=["GET", "POST"])
@admin_required
def create_chapter(novel_id: int):
    db = get_db()
    novel = db.execute("SELECT * FROM novels WHERE id = ?", (novel_id,)).fetchone()
    if novel is None:
        abort(404)

    max_num = db.execute(
        "SELECT COALESCE(MAX(number), 0) FROM chapters WHERE novel_id = ?", (novel_id,)
    ).fetchone()[0]
    suggested_number = max_num + 1

    if request.method == "POST":
        raw_number = request.form.get("number", "").strip()
        title = request.form.get("title", "").strip()
        content = request.form.get("content", "").strip()
        published_at = request.form.get("published_at", "").strip() or date.today().isoformat()

        error = None
        try:
            number = int(raw_number)
            if number < 1:
                raise ValueError
        except ValueError:
            number = suggested_number
            error = "O número do capítulo deve ser um inteiro maior ou igual a 1."

        if error is None and (not title or not content):
            error = "Preencha o título e o conteúdo do capítulo."

        if error is None:
            try:
                with db:
                    db.execute(
                        """
                        INSERT INTO chapters (novel_id, number, title, content, published_at)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (novel_id, number, title, content, published_at),
                    )
            except sqlite3.IntegrityError:
                error = f"Já existe um capítulo número {number} nesta obra (RN03)."
            else:
                flash(f"Capítulo {number} cadastrado com sucesso!", "success")
                return redirect(url_for("admin.novel_chapters", novel_id=novel_id))

        flash(error, "danger")
        form_data = {
            "number": raw_number,
            "title": title,
            "content": content,
            "published_at": published_at,
        }
        return render_template(
            "admin/chapter_form.html",
            novel=novel,
            chapter=form_data,
            is_edit=False,
        )

    default_data = {
        "number": suggested_number,
        "title": "",
        "content": "",
        "published_at": date.today().isoformat(),
    }
    return render_template(
        "admin/chapter_form.html",
        novel=novel,
        chapter=default_data,
        is_edit=False,
    )


@admin_bp.route(
    "/obras/<int:novel_id>/capitulos/<int:chapter_id>/editar", methods=["GET", "POST"]
)
@admin_required
def edit_chapter(novel_id: int, chapter_id: int):
    db = get_db()
    novel = db.execute("SELECT * FROM novels WHERE id = ?", (novel_id,)).fetchone()
    if novel is None:
        abort(404)

    chapter = db.execute(
        "SELECT * FROM chapters WHERE id = ? AND novel_id = ?",
        (chapter_id, novel_id),
    ).fetchone()
    if chapter is None:
        abort(404)

    if request.method == "POST":
        raw_number = request.form.get("number", "").strip()
        title = request.form.get("title", "").strip()
        content = request.form.get("content", "").strip()
        published_at = request.form.get("published_at", "").strip() or chapter["published_at"]

        error = None
        try:
            number = int(raw_number)
            if number < 1:
                raise ValueError
        except ValueError:
            number = chapter["number"]
            error = "O número do capítulo deve ser um inteiro maior ou igual a 1."

        if error is None and (not title or not content):
            error = "Preencha o título e o conteúdo do capítulo."

        if error is None:
            try:
                with db:
                    db.execute(
                        """
                        UPDATE chapters
                        SET number = ?, title = ?, content = ?, published_at = ?
                        WHERE id = ? AND novel_id = ?
                        """,
                        (number, title, content, published_at, chapter_id, novel_id),
                    )
            except sqlite3.IntegrityError:
                error = f"Já existe outro capítulo com o número {number} nesta obra (RN03)."
            else:
                flash(f"Capítulo {number} atualizado com sucesso!", "success")
                return redirect(url_for("admin.novel_chapters", novel_id=novel_id))

        flash(error, "danger")
        form_data = {
            "id": chapter_id,
            "number": raw_number,
            "title": title,
            "content": content,
            "published_at": published_at,
        }
        return render_template(
            "admin/chapter_form.html",
            novel=novel,
            chapter=form_data,
            is_edit=True,
        )

    return render_template(
        "admin/chapter_form.html",
        novel=novel,
        chapter=chapter,
        is_edit=True,
    )


@admin_bp.route(
    "/obras/<int:novel_id>/capitulos/<int:chapter_id>/excluir", methods=["POST"]
)
@admin_required
def delete_chapter(novel_id: int, chapter_id: int):
    db = get_db()
    chapter = db.execute(
        "SELECT id, number, title FROM chapters WHERE id = ? AND novel_id = ?",
        (chapter_id, novel_id),
    ).fetchone()
    if chapter is None:
        abort(404)

    with db:
        db.execute("DELETE FROM chapters WHERE id = ?", (chapter_id,))

    flash(f'Capítulo {chapter["number"]} ("{chapter["title"]}") excluído.', "info")
    return redirect(url_for("admin.novel_chapters", novel_id=novel_id))
