"""Testes automatizados dos requisitos funcionais, não funcionais e regras de negócio."""

from __future__ import annotations

import os
import re
import sqlite3
import tempfile
import unittest
from app import create_app
from database import get_db


class WebnovelsRequirementsTest(unittest.TestCase):
    def setUp(self):
        self.db_fd, self.db_path = tempfile.mkstemp(suffix=".db")
        self.upload_dir = tempfile.mkdtemp()
        self.app = create_app(
            {
                "TESTING": True,
                "DATABASE": self.db_path,
                "UPLOAD_FOLDER": self.upload_dir,
                "SECRET_KEY": "test-secret",
            }
        )
        self.client = self.app.test_client()

    def tearDown(self):
        os.close(self.db_fd)
        if os.path.exists(self.db_path):
            os.remove(self.db_path)

    def _get_csrf(self, html: str) -> str:
        match = re.search(r'name="csrf_token"\s+value="([^"]+)"', html)
        self.assertIsNotNone(match, "Token CSRF não encontrado no HTML")
        return match.group(1)

    def _login(self, email: str, password: str):
        resp = self.client.get("/login")
        csrf = self._get_csrf(resp.get_data(as_text=True))
        return self.client.post(
            "/login",
            data={"csrf_token": csrf, "email": email, "password": password},
            follow_redirects=True,
        )

    def test_guest_catalog_filters_and_reading_rn02_rf03_rf04_rf05(self):
        # Visitante acessa catálogo e filtra por autor, gênero e status (RF03, RN02)
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        body = resp.get_data(as_text=True)
        self.assertIn("Crônicas da Torre Cinzenta", body)
        self.assertIn("Estação Aurora-9", body)

        resp_filter = self.client.get("/?q=Rafael&status=Concluída")
        body_f = resp_filter.get_data(as_text=True)
        self.assertIn("Estação Aurora-9", body_f)
        self.assertNotIn("Crônicas da Torre Cinzenta", body_f)

        # Visitante lê capítulo livremente com controles de navegação e personalização (RF04, RF05)
        resp_ch = self.client.get("/obra/1/capitulo/1")
        self.assertEqual(resp_ch.status_code, 200)
        ch_html = resp_ch.get_data(as_text=True)
        self.assertIn("O Mapa que Respirava", ch_html)
        self.assertIn("Próximo Capítulo", ch_html)
        self.assertIn('data-theme="sepia"', ch_html)
        self.assertIn("reader.js", ch_html)

        # Visitante não pode acessar biblioteca nem painel admin (RN02)
        self.assertEqual(self.client.get("/biblioteca").status_code, 302)
        self.assertEqual(self.client.get("/admin/").status_code, 302)

    def test_register_security_progress_favorites_comments_rf06_rf07_rf08_rf09_rn05_rq05(self):
        # Cadastro de novo leitor (RF08) + verificação de senha com hash (RQ05)
        resp_reg_page = self.client.get("/cadastro")
        csrf = self._get_csrf(resp_reg_page.get_data(as_text=True))
        resp_reg = self.client.post(
            "/cadastro",
            data={
                "csrf_token": csrf,
                "name": "Carlos Silva",
                "email": "carlos@teste.local",
                "password": "senhaSuperSegura123",
                "confirm_password": "senhaSuperSegura123",
            },
            follow_redirects=True,
        )
        self.assertEqual(resp_reg.status_code, 200)
        self.assertIn("Carlos Silva", resp_reg.get_data(as_text=True))

        with self.app.app_context():
            db = get_db()
            user = db.execute(
                "SELECT id, password_hash, role FROM users WHERE email = ?",
                ("carlos@teste.local",),
            ).fetchone()
            self.assertEqual(user["role"], "leitor")
            self.assertNotEqual(user["password_hash"], "senhaSuperSegura123")
            self.assertTrue(len(user["password_hash"]) > 20)
            user_id = user["id"]

        # Leitor bloqueado no painel admin (RN01)
        self.assertEqual(self.client.get("/admin/").status_code, 403)

        # Leitura automática salva e atualiza progresso único (RF06, RN05)
        self.client.get("/obra/1/capitulo/1")
        self.client.get("/obra/1/capitulo/2")
        with self.app.app_context():
            db = get_db()
            rows = db.execute(
                """
                SELECT c.number FROM reading_progress rp
                JOIN chapters c ON c.id = rp.chapter_id
                WHERE rp.user_id = ? AND rp.novel_id = 1
                """,
                (user_id,),
            ).fetchall()
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["number"], 2)

        # Favoritar obra e consultar biblioteca pessoal (RF07)
        detail = self.client.get("/obra/1")
        csrf = self._get_csrf(detail.get_data(as_text=True))
        self.client.post("/obra/1/favoritar", data={"csrf_token": csrf}, follow_redirects=True)
        lib = self.client.get("/biblioteca")
        lib_html = lib.get_data(as_text=True)
        self.assertIn("Crônicas da Torre Cinzenta", lib_html)
        self.assertIn("Continuar Cap. 2", lib_html)

        # Publicar comentário no capítulo (RF09)
        ch2 = self.client.get("/obra/1/capitulo/2")
        csrf = self._get_csrf(ch2.get_data(as_text=True))
        resp_cm = self.client.post(
            "/obra/1/capitulo/2/comentar",
            data={"csrf_token": csrf, "content": "Excelente desenvolvimento na ponte!"},
            follow_redirects=True,
        )
        self.assertIn("Excelente desenvolvimento na ponte!", resp_cm.get_data(as_text=True))

    def test_admin_crud_unique_chapter_cascade_delete_and_backup_rf01_rf02_rf10_rn03_rn04_rq04_rq07(self):
        resp_login = self._login("admin@webnovels.local", "admin123")
        self.assertIn("Painel Admin", resp_login.get_data(as_text=True))

        # Painel admin com resumo (RF10)
        dash = self.client.get("/admin/")
        self.assertEqual(dash.status_code, 200)
        dash_html = dash.get_data(as_text=True)
        self.assertIn("Obras cadastradas", dash_html)
        self.assertIn("Capítulos publicados", dash_html)
        self.assertIn("Usuários registrados", dash_html)

        # Backup SQLite válido (RQ07)
        bkp = self.client.get("/admin/backup")
        self.assertEqual(bkp.status_code, 200)
        self.assertTrue(bkp.data.startswith(b"SQLite format 3\x00"))

        # Criar nova obra (RF01)
        new_form = self.client.get("/admin/obras/nova")
        csrf = self._get_csrf(new_form.get_data(as_text=True))
        resp_new = self.client.post(
            "/admin/obras/nova",
            data={
                "csrf_token": csrf,
                "title": "Lendas do Mar de Vidro",
                "author": "Ana Clara",
                "genres": "Fantasia, Aventura",
                "status": "Em andamento",
                "synopsis": "Uma jornada por mares cristalinos.",
                "cover_url": "",
            },
            follow_redirects=True,
        )
        self.assertEqual(resp_new.status_code, 200)
        self.assertIn("Lendas do Mar de Vidro", resp_new.get_data(as_text=True))

        with self.app.app_context():
            db = get_db()
            fk_on = db.execute("PRAGMA foreign_keys;").fetchone()[0]
            self.assertEqual(fk_on, 1)  # RQ04
            novel_id = db.execute(
                "SELECT id FROM novels WHERE title = ?", ("Lendas do Mar de Vidro",)
            ).fetchone()["id"]

        # Criar capítulo 1 e validar unicidade RN03 (RF02)
        ch_form = self.client.get(f"/admin/obras/{novel_id}/capitulos/novo")
        csrf = self._get_csrf(ch_form.get_data(as_text=True))
        self.client.post(
            f"/admin/obras/{novel_id}/capitulos/novo",
            data={
                "csrf_token": csrf,
                "number": "1",
                "title": "O Porto Cristalino",
                "published_at": "2026-03-01",
                "content": "Primeiro parágrafo.\n\nSegundo parágrafo.",
            },
            follow_redirects=True,
        )
        # Tentativa de duplicar número 1 deve ser bloqueada (RN03)
        dup_resp = self.client.post(
            f"/admin/obras/{novel_id}/capitulos/novo",
            data={
                "csrf_token": csrf,
                "number": "1",
                "title": "Duplicado",
                "published_at": "2026-03-02",
                "content": "Texto duplicado.",
            },
        )
        self.assertIn("Já existe um capítulo número 1", dup_resp.get_data(as_text=True))

        # Exclusão em cascata da Obra 1 deve remover capítulos, progresso, favoritos e comentários (RN04)
        dash = self.client.get("/admin/")
        csrf = self._get_csrf(dash.get_data(as_text=True))
        self.client.post("/admin/obras/1/excluir", data={"csrf_token": csrf}, follow_redirects=True)

        with self.app.app_context():
            db = get_db()
            self.assertIsNone(db.execute("SELECT id FROM novels WHERE id = 1").fetchone())
            self.assertEqual(db.execute("SELECT COUNT(*) FROM chapters WHERE novel_id = 1").fetchone()[0], 0)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM favorites WHERE novel_id = 1").fetchone()[0], 0)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM reading_progress WHERE novel_id = 1").fetchone()[0], 0)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM comments").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
