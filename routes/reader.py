"""Rotas de leitura de capítulos, progresso automático e comentários (RF04, RF05, RF06, RF09, RN05)."""

from __future__ import annotations

from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for
from database import get_db
from routes import login_required

reader_bp = Blueprint("reader", __name__)


@reader_bp.route("/obra/<int:novel_id>/capitulo/<int:chapter_number>")
def read_chapter(novel_id: int, chapter_number: int):
    """Exibe um capítulo com navegação sequencial, personalização visual e comentários."""
    db = get_db()
    novel = db.execute("SELECT * FROM novels WHERE id = ?", (novel_id,)).fetchone()
    if novel is None:
        abort(404)

    chapter = db.execute(
        "SELECT * FROM chapters WHERE novel_id = ? AND number = ?",
        (novel_id, chapter_number),
    ).fetchone()
    if chapter is None:
        abort(404)

    # Registro automático de progresso para usuário autenticado (RF06, RN02, RN05)
    user_id = session.get("user_id")
    if user_id:
        with db:
            db.execute(
                """
                INSERT INTO reading_progress (user_id, novel_id, chapter_id, updated_at)
                VALUES (?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(user_id, novel_id) DO UPDATE SET
                    chapter_id = excluded.chapter_id,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (user_id, novel_id, chapter["id"]),
            )

    prev_chapter = db.execute(
        """
        SELECT number, title FROM chapters
        WHERE novel_id = ? AND number < ?
        ORDER BY number DESC LIMIT 1
        """,
        (novel_id, chapter_number),
    ).fetchone()

    next_chapter = db.execute(
        """
        SELECT number, title FROM chapters
        WHERE novel_id = ? AND number > ?
        ORDER BY number ASC LIMIT 1
        """,
        (novel_id, chapter_number),
    ).fetchone()

    all_chapters = db.execute(
        "SELECT number, title FROM chapters WHERE novel_id = ? ORDER BY number ASC",
        (novel_id,),
    ).fetchall()

    comments = db.execute(
        """
        SELECT cm.id, cm.content, cm.created_at, cm.user_id, u.name AS author_name, u.role AS author_role
        FROM comments cm
        JOIN users u ON u.id = cm.user_id
        WHERE cm.chapter_id = ?
        ORDER BY cm.created_at DESC, cm.id DESC
        """,
        (chapter["id"],),
    ).fetchall()

    paragraphs = [p.strip() for p in chapter["content"].splitlines() if p.strip()]

    return render_template(
        "chapter_read.html",
        novel=novel,
        chapter=chapter,
        paragraphs=paragraphs,
        prev_chapter=prev_chapter,
        next_chapter=next_chapter,
        all_chapters=all_chapters,
        comments=comments,
    )


@reader_bp.route("/obra/<int:novel_id>/capitulo/<int:chapter_number>/comentar", methods=["POST"])
@login_required
def add_comment(novel_id: int, chapter_number: int):
    """Permite que leitores autenticados publiquem comentários no capítulo (RF09, RN02)."""
    db = get_db()
    chapter = db.execute(
        "SELECT id FROM chapters WHERE novel_id = ? AND number = ?",
        (novel_id, chapter_number),
    ).fetchone()
    if chapter is None:
        abort(404)

    content = request.form.get("content", "").strip()
    if not content:
        flash("Escreva um comentário antes de publicar.", "warning")
    elif len(content) > 2000:
        flash("O comentário deve ter no máximo 2000 caracteres.", "warning")
    else:
        with db:
            db.execute(
                "INSERT INTO comments (chapter_id, user_id, content) VALUES (?, ?, ?)",
                (chapter["id"], session["user_id"], content),
            )
        flash("Comentário publicado!", "success")

    return redirect(
        url_for("reader.read_chapter", novel_id=novel_id, chapter_number=chapter_number)
        + "#comentarios"
    )


@reader_bp.route("/comentario/<int:comment_id>/excluir", methods=["POST"])
@login_required
def delete_comment(comment_id: int):
    """Permite ao autor do comentário ou ao administrador removê-lo."""
    db = get_db()
    comment = db.execute(
        """
        SELECT cm.id, cm.user_id, c.novel_id, c.number AS chapter_number
        FROM comments cm
        JOIN chapters c ON c.id = cm.chapter_id
        WHERE cm.id = ?
        """,
        (comment_id,),
    ).fetchone()
    if comment is None:
        abort(404)

    if comment["user_id"] != session["user_id"] and session.get("user_role") != "admin":
        abort(403)

    with db:
        db.execute("DELETE FROM comments WHERE id = ?", (comment_id,))

    flash("Comentário removido.", "info")
    return redirect(
        url_for(
            "reader.read_chapter",
            novel_id=comment["novel_id"],
            chapter_number=comment["chapter_number"],
        )
        + "#comentarios"
    )
