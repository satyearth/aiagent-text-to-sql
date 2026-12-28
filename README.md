# Text-to-SQL Agent

A local-first AI agent that turns natural-language questions into validated SQL, query results, and interactive charts.

## Features

- Generate and execute read-only SQL with automatic correction.
- Import CSV, TSV, Excel, JSON, and Parquet files.
- Connect DuckDB, SQLite, PostgreSQL, MySQL, and SQL Server databases.
- Explore schema, query history, business glossary, and cached results.
- Visualize results and export CSV, Excel, SQL, or HTML.
- Connect 14 AI providers with model discovery and saved configuration.

## Screenshots

![Welcome screen](docs/screenshots/welcome.png)

![Query results](docs/screenshots/query-results.png)

![Interactive chart](docs/screenshots/chart-view.png)

## Quick Start

```powershell
git clone https://github.com/satyearth/aiagent-text-to-sql.git
cd aiagent-text-to-sql
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Open [http://127.0.0.1:8501](http://127.0.0.1:8501). Press Ctrl+C to stop the server. Use `--port 8502` if the default port is busy. On Linux/macOS, use `.venv/bin/python` instead.

Remote databases require optional drivers: `psycopg[binary]`, `pymysql`, or `pyodbc`.

## Usage

1. Open **Provider & API**, choose a provider and model, and save the API key if required.
2. Upload a dataset or connect a read-only database.
3. Ask a question using Auto or Generate SQL mode.
4. Review the generated SQL, table, and chart, then export the results.

Example: *Which regions earned the most in Q4 2025? Include order counts.*

## AI Providers

OpenAI, Anthropic, Google Gemini, NVIDIA NIM, DeepSeek, xAI, Groq, Mistral, OpenRouter, Together AI, Hugging Face, Ollama, LM Studio, and custom OpenAI-compatible endpoints.

Configure the provider and model in **Provider & API**. Use model discovery where available.

## Technology Stack

Python · FastAPI · DuckDB · SQLGlot · Pandas · Plotly · HTML/CSS/JavaScript

## Privacy and Security

The server binds to loopback only. API keys are saved in a Git-ignored plaintext `.env` file and are not sent back to the browser. Conversations and bounded results are stored locally; uploaded files stay in memory. Questions and enabled context go to the selected AI provider, with sample values and result rows off by default. Use read-only database credentials.

## Documentation

- [Design system](DESIGN.md)
- [Font licenses](web/fonts/LICENSES.txt)

Run regression tests with `python -m unittest test_regression -q`.
