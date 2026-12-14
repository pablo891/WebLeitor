"""Camada de acesso ao banco de dados SQLite 3 (RQ04, RQ05, RQ06, RQ07)."""

from __future__ import annotations

import os
import sqlite3
from datetime import date
from flask import current_app, g
from werkzeug.security import generate_password_hash


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'leitor' CHECK (role IN ('leitor', 'admin')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS novels (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    author TEXT NOT NULL,
    synopsis TEXT NOT NULL,
    genres TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Em andamento'
        CHECK (status IN ('Em andamento', 'Concluída', 'Hiato')),
    cover_image TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS chapters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    novel_id INTEGER NOT NULL,
    number INTEGER NOT NULL CHECK (number >= 1),
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    published_at TEXT NOT NULL,
    FOREIGN KEY (novel_id) REFERENCES novels(id) ON DELETE CASCADE,
    UNIQUE (novel_id, number)
);

CREATE TABLE IF NOT EXISTS reading_progress (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    novel_id INTEGER NOT NULL,
    chapter_id INTEGER NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (novel_id) REFERENCES novels(id) ON DELETE CASCADE,
    FOREIGN KEY (chapter_id) REFERENCES chapters(id) ON DELETE CASCADE,
    UNIQUE (user_id, novel_id)
);

CREATE TABLE IF NOT EXISTS favorites (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    novel_id INTEGER NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (novel_id) REFERENCES novels(id) ON DELETE CASCADE,
    UNIQUE (user_id, novel_id)
);

CREATE TABLE IF NOT EXISTS comments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chapter_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    content TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (chapter_id) REFERENCES chapters(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_chapters_novel_number ON chapters (novel_id, number);
CREATE INDEX IF NOT EXISTS idx_progress_user_novel ON reading_progress (user_id, novel_id);
CREATE INDEX IF NOT EXISTS idx_favorites_user ON favorites (user_id, novel_id);
CREATE INDEX IF NOT EXISTS idx_comments_chapter ON comments (chapter_id, created_at);
"""


def get_db() -> sqlite3.Connection:
    """Retorna a conexão SQLite da requisição atual com chaves estrangeiras ativadas (RQ04)."""
    if "db" not in g:
        db_path = current_app.config["DATABASE"]
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        g.db = conn
    return g.db


def close_db(_exception=None) -> None:
    """Fecha a conexão SQLite ao fim da requisição."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(seed: bool = True) -> None:
    """Inicializa o esquema do banco e popula dados iniciais caso esteja vazio."""
    db = get_db()
    with db:
        db.executescript(SCHEMA_SQL)
        db.execute("PRAGMA foreign_keys = ON;")
    if seed:
        seed_initial_data(db)


def seed_initial_data(db: sqlite3.Connection) -> None:
    """Popula usuários e obras de exemplo apenas na primeira inicialização."""
    user_count = db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if user_count > 0:
        return

    with db:
        # Usuários padrão para demonstração (RQ05: senhas sempre com hash seguro)
        db.execute(
            "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, ?)",
            ("Administrador", "admin@webnovels.local", generate_password_hash("admin123"), "admin"),
        )
        cur_reader = db.execute(
            "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, ?)",
            ("Mariana Leitora", "leitor@webnovels.local", generate_password_hash("leitor123"), "leitor"),
        )
        reader_id = cur_reader.lastrowid

        # Obras iniciais (RF01, RF03)
        novels_data = [
            (
                "Crônicas da Torre Cinzenta",
                "Helena Vasconcelos",
                "Após o colapso dos reinos do norte, um cartógrafo solitário descobre mapas que mudam de forma a cada lua cheia. Para salvar sua cidade da névoa eterna, ele precisa escalar a Torre Cinzenta e desvendar o segredo de seus antigos arquitetos.",
                "Fantasia, Aventura, Mistério",
                "Em andamento",
                "/static/img/cover-cronicas.svg",
            ),
            (
                "Estação Aurora-9",
                "Rafael K. Mendes",
                "Na órbita de um gigante gasoso, a engenheira de comunicações Lúcia intercepta uma transmissão datada de vinte anos no futuro. Isolada a bordo da Estação Aurora-9, ela terá de decidir se segue os protocolos ou reescreve o destino da tripulação.",
                "Ficção Científica, Suspense",
                "Concluída",
                "/static/img/cover-estacao.svg",
            ),
            (
                "O Alquimista da Rua das Lanternas",
                "Beatriz Takahashi",
                "Em uma metrópole movida a relógios a vapor e memórias engarrafadas, um jovem aprendiz herda uma pequena oficina onde cada poção cobra um preço emocional inesperado.",
                "Fantasia, Drama, Slice of Life",
                "Hiato",
                "/static/img/cover-alquimista.svg",
            ),
        ]

        novel_ids = []
        for novel in novels_data:
            cur = db.execute(
                """
                INSERT INTO novels (title, author, synopsis, genres, status, cover_image)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                novel,
            )
            novel_ids.append(cur.lastrowid)

        today_str = date.today().isoformat()

        chapters_data = [
            # Crônicas da Torre Cinzenta
            (
                novel_ids[0],
                1,
                "O Mapa que Respirava",
                (
                    "O vento de outono atravessava as frestas da oficina de Dário trazendo o cheiro úmido de pedra molhada e cinzas antigas. "
                    "Sobre a mesa de carvalho, o pergaminho que ele comprara de um mercador errante parecia comum à primeira vista: tinta sépia, margens gastas e uma rosa dos ventos desenhada com precisão cirúrgica.\n\n"
                    "Mas quando a lamparina a óleo tremeluziu, as linhas da cordilheira deslizaram alguns milímetros para o leste, como se o próprio território estivesse se espreguiçando sob a luz quente.\n\n"
                    "Dário aproximou a lupa. No centro exato do vale, onde nenhuma carta real registrava qualquer construção, surgira o desenho minúsculo de uma torre sem janelas. Ao lado dela, uma nota escrita com caligrafia firme dizia apenas: 'A névoa lembra quem a atravessa.'"
                ),
                "2026-01-10",
            ),
            (
                novel_ids[0],
                2,
                "A Ponte dos Relojoeiros",
                (
                    "Na manhã seguinte, o cais estava coberto por uma bruma espessa que abafava o som das carroças. Dário prendeu o tubo de couro com os mapas às costas e caminhou até a Ponte dos Relojoeiros, ponto de encontro tradicional dos guias que ousavam cruzar a fronteira norte.\n\n"
                    "Apenas uma pessoa o aguardava sob o arco de pedra: Clara, ex-batedora da guarda fluvial, com um casaco remendado e uma lanterna de vidro azul pendurada no cinto.\n\n"
                    "— Você tem certeza de que quer ir hoje? — perguntou ela, observando a neblina engolir as primeiras árvores da estrada. — Quem volta daquela direção raramente conta a mesma história duas vezes.\n\n"
                    "— Não preciso de histórias repetidas — respondeu Dário, ajustando o chapéu. — Preciso saber por que o mapa marcou o caminho com o meu nome."
                ),
                "2026-01-18",
            ),
            (
                novel_ids[0],
                3,
                "Ecos sob a Pedra",
                (
                    "Três horas dentro da floresta cinzenta, o som dos passos mudou. Em vez de terra úmida, as botas de ambos passaram a ecoar sobre lajes hexagonais perfeitamente encaixadas, ocultas sob uma fina camada de musgo prateado.\n\n"
                    "A lanterna azul de Clara começou a vibrar suavemente. À frente, recortando o céu pálido, erguia-se a silhueta silenciosa da Torre Cinzenta — muito maior do que qualquer gravura poderia sugerir.\n\n"
                    "A porta principal já estava entreaberta, como se esperasse por visitantes atrasados há séculos."
                ),
                today_str,
            ),
            # Estação Aurora-9
            (
                novel_ids[1],
                1,
                "Sinal na Frequência Morta",
                (
                    "A sala de telemetria da Estação Aurora-9 era o lugar mais silencioso do setor orbital, exceto pelo zumbido constante dos recicladores de oxigênio. Lúcia tomava seu terceiro café sem açúcar quando o monitor auxiliar piscou em âmbar.\n\n"
                    "A faixa 1420 MHz estava vazia havia quatro anos. Ainda assim, um pacote de dados limpo, compactado com a assinatura da própria Aurora-9, começou a preencher a tela linha por linha.\n\n"
                    "O cabeçalho indicava a data de envio: 14 de novembro de 2046. Vinte anos à frente do relógio atômico da estação."
                ),
                "2025-11-02",
            ),
            (
                novel_ids[1],
                2,
                "Protocolo de Retorno",
                (
                    "A mensagem continha apenas três coordenadas orbitais e uma gravação de áudio de dezenove segundos. Lúcia colocou os fones e aumentou o ganho do receptor.\n\n"
                    "Através da estática suave, ouviu a própria voz, mais calma e mais cansada: 'Não desligue o escudo térmico no ciclo 42. O erro não está nos sensores — está no mapa de trajetória.'\n\n"
                    "Lúcia olhou para o cronômetro principal da cabine. Faltavam exatamente seis horas para o ciclo 42."
                ),
                "2025-11-15",
            ),
            # O Alquimista da Rua das Lanternas
            (
                novel_ids[2],
                1,
                "Frascos de Chuva",
                (
                    "A Rua das Lanternas nunca dormia de verdade; apenas diminuía o ritmo quando as engrenagens da torre central soavam meia-noite. No número 14, por trás de uma vitrine embaçada, Tomás etiquetava pequenos frascos de vidro verde.\n\n"
                    "Cada vidro guardava algo que ninguém conseguiria comprar no mercado comum: o alívio de uma carta esperada, o silêncio da primeira chuva de verão, ou cinco minutos de coragem emprestada.\n\n"
                    "Quando o sininho da porta tocou naquela noite chuvosa, Tomás soube imediatamente que o visitante não procurava um tônico comum."
                ),
                "2025-09-20",
            ),
        ]

        first_chapter_id = None
        for idx, chapter in enumerate(chapters_data):
            cur = db.execute(
                """
                INSERT INTO chapters (novel_id, number, title, content, published_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                chapter,
            )
            if idx == 0:
                first_chapter_id = cur.lastrowid

        # Exemplo de favorito, progresso e comentário para a leitora de demonstração
        if first_chapter_id is not None:
            db.execute(
                "INSERT INTO favorites (user_id, novel_id) VALUES (?, ?)",
                (reader_id, novel_ids[0]),
            )
            db.execute(
                "INSERT INTO reading_progress (user_id, novel_id, chapter_id) VALUES (?, ?, ?)",
                (reader_id, novel_ids[0], first_chapter_id),
            )
            db.execute(
                "INSERT INTO comments (chapter_id, user_id, content) VALUES (?, ?, ?)",
                (
                    first_chapter_id,
                    reader_id,
                    "Adorei a atmosfera misteriosa logo no primeiro capítulo! Mal posso esperar para ver o interior da torre.",
                ),
            )


def init_app(app) -> None:
    """Registra o fechamento automático de conexão e inicializa o banco."""
    app.teardown_appcontext(close_db)
    with app.app_context():
        init_db(seed=True)
