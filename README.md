# Text-to-SQL Agent

A lightweight AI-powered data analysis assistant that converts natural language into SQL queries, interactive charts, and insights.

## Features

- Natural language to SQL generation, validation, and execution.
- Auto and Generate SQL modes with distinct response hierarchies.
- Compact KPI cards for single-value results, interactive tables, and charts.
- Multiple file uploads and read-only database connections.
- 14 AI providers with model discovery, selection, and local/cloud support.
- Automatic SQL error correction and safe read-only validation.
- Chat history management with search and compact Rename/Delete menu.
- Result exports (CSV, Excel, SQL, interactive HTML chart).
- Persistent local configuration and conversation history.
- Minimal light and dark modes with local-first privacy controls.

## Screenshots

### Chat Interface

![Text-to-SQL Agent chat interface](docs/screenshots/chat-interface.png)

### Query Results

![Text-to-SQL Agent query results](docs/screenshots/query-results.png)

## Supported Data Sources

| Files | Databases |
|---|---|
| CSV, TSV, Excel, JSON, Parquet | DuckDB, SQLite, PostgreSQL, MySQL, SQL Server |

## AI Providers

NVIDIA NIM, OpenAI, Anthropic, Gemini, DeepSeek, Groq, OpenRouter, Mistral, xAI, Together AI, Hugging Face, Ollama, LM Studio, and custom OpenAI-compatible endpoints.

## Installation

```bash
git clone https://github.com/satyearth/aiagent-text-to-sql.git
cd aiagent-text-to-sql
python -m venv .venv
```

Windows:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Linux/macOS:

```bash
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py
```

External database connections require optional drivers. Linux/macOS instructions are provided but have not been independently tested.

## Usage

1. Select an AI provider and configure your API key in Settings.
2. Upload a dataset or connect a database.
3. Ask questions in natural language.
4. Explore SQL queries, results, charts, and insights.

Example questions:

- What is the total revenue?
- Show monthly sales trends.
- Which products generate the highest profit?

## Technology Stack

Python · Streamlit · DuckDB · SQLGlot · Pandas · Plotly

## Security & Privacy

- Read-only SQL validation and restricted local execution.
- API keys saved locally in `.env` (plaintext, excluded from Git).
- Dataset sample and result sharing disabled by default.
- Cloud providers receive questions and permitted context.
- Local AI inference supported through Ollama and LM Studio.
- External databases should use read-only credentials.

## Verification

35 regression tests passed. NVIDIA NIM, DuckDB, and SQLite were live-tested. Other AI provider and external database integrations were mock-tested.

Known issues: Pillow advisories (`GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940`) remain pending a compatible patched release.
