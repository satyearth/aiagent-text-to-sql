# Text-to-SQL Agent

A local AI-powered workspace that turns natural-language questions into validated SQL, query results, and interactive charts.

## Features

- Auto and Generate SQL modes, safe read-only execution, and SQL correction.
- CSV, TSV, Excel, JSON, Parquet; DuckDB, SQLite, PostgreSQL, MySQL, SQL Server.
- 14 local and cloud AI providers, model discovery, and saved configuration.
- Conversation history, schema preview, business glossary, and query caching.
- Interactive charts, result tables, SQL, CSV/Excel/HTML exports, and light/dark modes.

## Interface

![Text-to-SQL workspace](docs/screenshots/chat-interface.png)

![Query result (synthetic example)](docs/screenshots/query-results.png)

## Quick start

```powershell
git clone https://github.com/satyearth/aiagent-text-to-sql.git
cd aiagent-text-to-sql
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Open **http://127.0.0.1:8501**. Use `--port 8502` if the default port is occupied. On Linux/macOS, use `.venv/bin/python` instead.

Already installed? Pull the latest changes, install the updated requirements in your existing virtual environment, and launch with `python app.py`. The old Streamlit launch command is no longer used.

## Usage

1. Open Settings, select your provider, configure a model and save your API key.
2. Upload data or connect a read-only database.
3. Ask a question, then inspect results, charts, or generated SQL.

Example: *Which products generated the most revenue last month?*

## Providers

NVIDIA NIM, OpenAI, Anthropic, Gemini, DeepSeek, Groq, OpenRouter, Mistral, xAI, Together AI, Hugging Face, Ollama, LM Studio, and custom OpenAI-compatible endpoints.

Remote databases require their optional drivers: `psycopg[binary]`, `pymysql`, or `pyodbc`.

## Privacy

The server binds to loopback only. API keys are saved locally in plaintext `.env` (ignored by Git). Saved conversations and bounded results are stored in `.analyst_state.json`. Uploaded data is in memory; reconnect after restarting. Questions and enabled context are sent to the selected AI provider. Samples and result sharing are off by default. Use read-only database credentials. SQL generated for a previous connection must be regenerated before execution on a new source.

## Stack

Python · FastAPI · DuckDB · SQLGlot · Pandas · Plotly · HTML/CSS/JavaScript

Run regression tests: `python -m unittest test_regression -q`.
