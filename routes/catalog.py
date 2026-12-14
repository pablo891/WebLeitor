"""Rotas do catálogo, detalhes de obra e biblioteca pessoal (RF03, RF06, RF07, RN02)."""

from __future__ import annotations

from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for
from database import get_db
from routes import is_safe_redirect_url, login_required

catalog_bp = Blueprint("catalog", __name__)

VALID_STATUSES = ("Em andamento", "Concluída", "Hiato")


def _extract_all_genres(db) -> list[str]:
    rows = db.execute("SELECT genres FROM novels").fetchall()
    genres_set: set[str] = set()
    for row in rows:
        for genre in row["genres"].split(","):
            cleaned = genre.strip()
            if cleaned:
                genres_set.add(cleaned)
    return sorted(genres_set, key=lambda item: item.lower())


@catalog_bp.route("/")
def index():
    """Catálogo público com busca por título/autor e filtros por gênero e status (RF03)."""
    db = get_db()
    query_text = request.args.get("q", "").strip()
    selected_genre = request.args.get("genero", "").strip()
    selected_status = request.args.get("status", "").strip()

    sql = """
        SELECT
            n.*,
            (SELECT COUNT(*) FROM chapters c WHERE c.novel_id = n.id) AS chapter_count
        FROM novels n
        WHERE 1 = 1
    """
    params: list = []

    if query_text:
        sql += " AND (LOWER(n.title) LIKE LOWER(?) OR LOWER(n.author) LIKE LOWER(?))"
        like_term = f"%{query_text}%"
        params.extend([like_term, like_term])

    if selected_status in VALID_STATUSES:
        sql += " AND n.status = ?"
        params.append(selected_status)

    sql += " ORDER BY n.created_at DESC, n.id DESC"
    novels = db.execute(sql, params).fetchall()

    # Filtragem exata por gênero (separado por vírgula)
    if selected_genre:
        target = selected_genre.lower()
        novels = [
            n
            for n in novels
            if any(g.strip().lower() == target for g in n["genres"].split(","))
        ]

    user_id = session.get("user_id")
    favorites_ids: set[int] = set()
    progress_map: dict[int, dict] = {}

    if user_id:
        fav_rows = db.execute(
            "SELECT novel_id FROM favorites WHERE user_id = ?", (user_id,)
        ).fetchall()
        favorites_ids = {row["novel_id"] for row in fav_rows}

        prog_rows = db.execute(
            """
            SELECT rp.novel_id, c.number AS chapter_number, c.title AS chapter_title
            FROM reading_progress rp
            JOIN chapters c ON c.id = rp.chapter_id
            WHERE rp.user_id = ?
            """,
            (user_id,),
        ).fetchall()
        progress_map = {row["novel_id"]: dict(row) for row in prog_rows}

    all_genres = _extract_all_genres(db)

    return render_template(
        "catalog.html",
        novels=novels,
        all_genres=all_genres,
        statuses=VALID_STATUSES,
        query_text=query_text,
        selected_genre=selected_genre,
        selected_status=selected_status,
        favorites_ids=favorites_ids,
        progress_map=progress_map,
    )


@catalog_bp.route("/obra/<int:novel_id>")
def novel_detail(novel_id: int):
    """Página da obra com sinopse, índice de capítulos, favorito e retomada rápida."""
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

    user_id = session.get("user_id")
    is_favorite = False
    progress = None

    if user_id:
        fav = db.execute(
            "SELECT 1 FROM favorites WHERE user_id = ? AND novel_id = ?",
            (user_id, novel_id),
        ).fetchone()
        is_favorite = fav is not None

        progress = db.execute(
            """
            SELECT rp.chapter_id, rp.updated_at, c.number AS chapter_number, c.title AS chapter_title
            FROM reading_progress rp
            JOIN chapters c ON c.id = rp.chapter_id
            WHERE rp.user_id = ? AND rp.novel_id = ?
            """,
            (user_id, novel_id),
        ).fetchone()

    genres_list = [g.strip() for g in novel["genres"].split(",") if g.strip()]

    return render_template(
        "novel_detail.html",
        novel=novel,
        genres_list=genres_list,
        chapters=chapters,
        is_favorite=is_favorite,
        progress=progress,
    )


@catalog_bp.route("/obra/<int:novel_id>/favoritar", methods=["POST"])
@login_required
def toggle_favorite(novel_id: int):
    """Adiciona ou remove obra da biblioteca pessoal (RF07, RN02)."""
    db = get_db()
    novel = db.execute("SELECT id, title FROM novels WHERE id = ?", (novel_id,)).fetchone()
    if novel is None:
        abort(404)

    user_id = session["user_id"]
    existing = db.execute(
        "SELECT id FROM favorites WHERE user_id = ? AND novel_id = ?",
        (user_id, novel_id),
    ).fetchone()

    with db:
        if existing:
            db.execute("DELETE FROM favorites WHERE id = ?", (existing["id"],))
            flash(f'"{novel["title"]}" removida da sua biblioteca.', "info")
        else:
            db.execute(
                "INSERT INTO favorites (user_id, novel_id) VALUES (?, ?)",
                (user_id, novel_id),
            )
            flash(f'"{novel["title"]}" adicionada à sua biblioteca!', "success")

    next_url = request.form.get("next")
    if is_safe_redirect_url(next_url):
        return redirect(next_url)
    return redirect(url_for("catalog.novel_detail", novel_id=novel_id))


@catalog_bp.route("/biblioteca")
@login_required
def library():
    """Biblioteca pessoal do leitor autenticado com favoritos e histórico de leitura (RF06, RF07)."""
    db = get_db()
    user_id = session["user_id"]

    favorite_novels = db.execute(
        """
        SELECT
            n.*,
            (SELECT COUNT(*) FROM chapters c WHERE c.novel_id = n.id) AS chapter_count,
            pc.number AS last_chapter_number,
            pc.title AS last_chapter_title,
            rp.updated_at AS last_read_at
        FROM favorites f
        JOIN novels n ON n.id = f.novel_id
        LEFT JOIN reading_progress rp ON rp.novel_id = n.id AND rp.user_id = f.user_id
        LEFT JOIN chapters pc ON pc.id = rp.chapter_id
        WHERE f.user_id = ?
        ORDER BY COALESCE(rp.updated_at, f.created_at) DESC
        """,
        (user_id,),
    ).fetchall()

    recent_progress = db.execute(
        """
        SELECT
            n.id AS novel_id,
            n.title AS novel_title,
            n.author,
            n.cover_image,
            n.status,
            c.number AS chapter_number,
            c.title AS chapter_title,
            rp.updated_at,
            (SELECT COUNT(*) FROM chapters ch WHERE ch.novel_id = n.id) AS chapter_count
        FROM reading_progress rp
        JOIN novels n ON n.id = rp.novel_id
        JOIN chapters c ON c.id = rp.chapter_id
        WHERE rp.user_id = ?
        ORDER BY rp.updated_at DESC
        """,
        (user_id,),
    ).fetchall()

    return render_template(
        "library.html",
        favorite_novels=favorite_novels,
        recent_progress=recent_progress,
    )
