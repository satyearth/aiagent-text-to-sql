# Text-to-SQL Agent

A local AI-powered workspace that turns natural-language questions into validated SQL, query results, and interactive charts.

## Features

- Auto and Generate SQL modes, safe read-only execution, and automatic SQL correction.
- CSV, TSV, Excel (`.xlsx`/`.xls`), JSON, and Parquet uploads; DuckDB, SQLite, PostgreSQL, MySQL, and SQL Server connections.
- 14 local and cloud AI providers, model discovery, and saved configuration.
- Conversation history with `Ctrl+K` search, schema preview, business glossary, and query caching.
- Interactive charts, tabular results, numbered SQL blocks, CSV/Excel/SQL/HTML exports, and light/dark modes.
- Responsive desktop, tablet, and mobile layouts with self-hosted typography and zero external font requests.

## Interface

![Welcome screen](docs/screenshots/welcome.png)

![Query results table](docs/screenshots/query-results.png)

| SQL view | Interactive chart |
|---|---|
| ![SQL view](docs/screenshots/sql-view.png) | ![Chart view](docs/screenshots/chart-view.png) |

| Dark mode | Settings |
|---|---|
| ![Dark mode](docs/screenshots/dark-mode.png) | ![Settings](docs/screenshots/settings.png) |

<p align="center">
  <img src="docs/screenshots/mobile.png" alt="Mobile layout" width="300">
</p>

## Quick start

```powershell
git clone https://github.com/satyearth/aiagent-text-to-sql.git
cd aiagent-text-to-sql
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Open **http://127.0.0.1:8501**. Pass `--port 8502` if the default port is busy. On Linux/macOS, use `.venv/bin/python` instead.

## Usage

1. Open **Provider & API**, pick a provider, set a model ID, and save your API key.
2. Upload a dataset or connect a read-only database.
3. Ask a question, then inspect the table, chart, or SQL output.

Example: *Which regions earned the most in Q4 2025? Include order counts.*

## Providers

NVIDIA NIM, OpenAI, Anthropic, Gemini, DeepSeek, Groq, OpenRouter, Mistral, xAI, Together AI, Hugging Face, Ollama, LM Studio, and custom OpenAI-compatible endpoints.

Remote databases require optional drivers: `psycopg[binary]`, `pymysql`, or `pyodbc`.

## Privacy

The server binds to loopback only. API keys are stored locally in plaintext `.env` (git-ignored) and never sent back to the browser. Conversations and bounded results live in `.analyst_state.json`; uploaded files stay in memory and need to be reconnected after a restart. Questions and enabled context are sent to the configured AI provider, while sample values and result rows stay off by default. Use read-only database credentials.

## Fonts & licenses

Bundled webfonts (`Inter`, `Source Serif 4`, and `JetBrains Mono`) are served locally under `web/fonts/` under the SIL Open Font License 1.1. See [web/fonts/LICENSES.txt](web/fonts/LICENSES.txt).

## Stack

Python · FastAPI · DuckDB · SQLGlot · Pandas · Plotly · HTML/CSS/JavaScript

Run tests: `python -m unittest test_regression -q`.
