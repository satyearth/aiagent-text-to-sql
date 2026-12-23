# Text-to-SQL Agent

A lightweight AI-powered data analysis assistant that converts natural language into SQL queries, interactive charts, and insights.

## Features

- Natural language to SQL generation and execution.
- Auto and Generate SQL modes.
- 14 AI providers with local and cloud model support.
- Multiple file formats and database connections.
- SQL validation and automatic error correction.
- Schema discovery and conversational analysis.
- Interactive charts and result exports.
- Persistent API settings and conversation history.
- Minimal light and dark interface.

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

32 regression tests passed. NVIDIA, DuckDB, and SQLite were live-tested. Other AI provider and external database integrations were mock-tested.

Known issue: Pillow advisory GHSA-rr9w-vmjp-9cg9 remains pending a compatible patched release.
