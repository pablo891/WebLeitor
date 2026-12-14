# Sistema Web Leitor de Webnovels

Aplicação web simples, responsiva e modular desenvolvida em **Python**, **Flask** e **SQLite 3**, baseada no Documento de Requisitos do projeto.

## Funcionalidades Implementadas

- **RF01 — Gestão de Obras:** Cadastro, edição, exclusão (com remoção em cascata — RN04) e consulta de webnovels com título, autor, sinopse, gêneros, status (`Em andamento`, `Concluída`, `Hiato`) e capa (upload ou URL).
- **RF02 — Gestão de Capítulos:** Cadastro, edição, exclusão e ordenação numérica de capítulos vinculados a cada obra, com unicidade sequencial por obra (RN03).
- **RF03 — Catálogo com Busca e Filtros:** Pesquisa por título ou autor e filtragem por gênero e status.
- **RF04 — Leitor Sequencial:** Navegação entre capítulo anterior, próximo capítulo, seletor rápido e retorno ao índice da obra.
- **RF05 / RT03 — Personalização Visual:** Ajuste de tamanho da fonte, tema (`Claro`, `Sépia`, `Escuro`) e largura da área de texto sem recarregar a página, salvo em `localStorage`.
- **RF06 / RN05 — Progresso Automático:** Registro único e automático do último capítulo acessado por obra para usuários autenticados, com botão de retomada rápida.
- **RF07 — Biblioteca Pessoal:** Favoritar obras e acompanhar leituras em andamento na página **Minha Biblioteca**.
- **RF08 / RN01 / RN02 — Controle de Acesso:** Cadastro, login e logout com perfis **Leitor** e **Administrador**; visitantes podem navegar e ler capítulos livremente.
- **RF09 — Comentários:** Publicação e visualização de comentários em cada capítulo.
- **RF10 / RQ07 — Painel Administrativo e Backup:** Resumo de obras, capítulos, usuários e comentários, além de botão para download imediato de cópia consistente do banco SQLite (`.db`).

## Como Executar

No Windows (PowerShell), na pasta do projeto:

```powershell
.\.venv\Scripts\python.exe app.py
```

Ou, em um novo ambiente Python 3.10+:

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Depois acesse: `http://127.0.0.1:5000`

## Contas de Demonstração (criadas automaticamente)

- **Administrador:** `admin@webnovels.local` / `admin123`
- **Leitor:** `leitor@webnovels.local` / `leitor123`

## Estrutura do Projeto (RQ06)

- `app.py` — Factory da aplicação Flask, configuração e proteção CSRF.
- `database.py` — Conexão SQLite com `PRAGMA foreign_keys = ON`, esquema relacional e carga inicial.
- `routes/` — Blueprints separados (`auth.py`, `catalog.py`, `reader.py`, `admin.py`).
- `templates/` — Templates HTML (Jinja2) separados por área (`auth/`, `admin/`).
- `static/` — Folha de estilos (`css/style.css`), script do leitor (`js/reader.js`), capas (`img/`) e uploads (`uploads/`).
- `instance/webnovels.db` — Banco de dados SQLite em arquivo único (backup simples via cópia do arquivo ou pelo Painel Admin).

## Deploy na Vercel

- **Preset:** Flask (ou "Other"). **Build/Install/Output Command:** deixar vazios.
- **Variável de ambiente:** `SECRET_KEY` (string longa e aleatória).
- Na Vercel o banco SQLite e os uploads ficam em `/tmp` (temporário): os dados voltam ao estado inicial de tempos em tempos. Serve para demonstração; para persistência real, use um banco externo (Postgres/Turso) e armazenamento de arquivos (Vercel Blob).
