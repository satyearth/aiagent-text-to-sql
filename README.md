# Text-to-SQL Agent

A lightweight, secure, provider-independent **Text-to-SQL Agent** built with Python, Streamlit, DuckDB, SQLGlot, and Plotly. Upload local datasets or connect read-only SQL databases, ask questions in natural language (English, Hindi/Hinglish, or other languages supported by your chosen model), and inspect validated SQL, tabular results, interactive charts, and grounded explanations.

Repository: https://github.com/satyearth/aiagent-text-to-sql.git

## Features

- **Minimal Dual-Theme Interface:** Warm-neutral Light (`#F7F6F2` / `#EFEEE9` / `#FFFFFF`) and Dark (`#121210` / `#191815` / `#24231F`) themes with `Inter` typography, `256px` collapsible sidebar (`280px` mobile drawer), searchable date-grouped chat history (rename/delete), centered empty welcome screen, and unified bottom composer. Shared design tokens live in [DESIGN.md](DESIGN.md).
- **Two Execution Modes:**
  - **Auto** (default): Understands intent, links relevant schema, generates and validates SQL, executes queries safely, and returns concise summaries, tables, charts, and progressive-disclosure `Details & checks`.
  - **Generate SQL**: Generates and validates SQL without executing it—copy or run explicitly afterward.
- **14 AI Providers:** NVIDIA NIM, OpenAI, Anthropic Claude, Google Gemini, DeepSeek, Groq, OpenRouter, Mistral AI, xAI, Together AI, Hugging Face, Ollama (local), LM Studio (local), and custom OpenAI-compatible endpoints. Includes per-provider credential isolation, dynamic model discovery, manual model fallback, reasoning-model handling, and `response_format` fallback.
- **Multi-Source Data Support:** Upload CSV, TSV, Excel (`.xlsx`, multi-sheet), Parquet, and JSON files (queried via in-memory DuckDB), or connect read-only to SQLite, DuckDB, PostgreSQL, MySQL, and Microsoft SQL Server (lazy-loaded drivers).
- **Schema Intelligence & Scoped Glossary:** Abbreviation/synonym matching (`cust_id`, `ord_dt`, `net_amt`, `prod_cat`), PK/FK/bridge relationship detection, schema compression for wide schemas, and AST-validated user metrics under **Settings -> Glossary**.
- **Verification, Self-Correction & Caching:** Deterministic semantic SQL verification, selective non-executing `EXPLAIN` inspection, automatic SQL correction (up to 3 retries for token/parse/semantic/execution errors, cleanly separated from AI API errors), bounded stdlib LRU+TTL query/schema caches, and structured source-isolated conversational memory.
- **Interactive Charts & Exports:** 12+ theme-aware Plotly charts plus CSV, Excel, SQL, and interactive HTML chart downloads.

## Technology Stack

- **UI & Visualization:** Streamlit, custom CSS (`style.css`), Plotly
- **SQL & Data:** DuckDB, SQLGlot, Pandas, OpenPyXL, PyArrow, SQLAlchemy (optional DB drivers loaded lazily)
- **AI & Configuration:** OpenAI Python SDK, httpx2, `python-dotenv`

## Project Structure

```text
app.py                # Streamlit UI, sidebar/topbar/composer, Data sources & Settings dialogs
ai_agent.py           # Intent routing, schema linking, planning, retry loop, verification, memory
providers.py          # 14-provider registry, OpenAI/Anthropic/Gemini adapters, secret redaction
sql_engine.py         # DuckDB/SQLite/SQLAlchemy I/O, AST + semantic checks, EXPLAIN, LRU+TTL cache
visualization.py      # Theme-aware Plotly chart selection, series colors, scalar KPIs
storage.py            # Non-secret local JSON persistence (conversations, glossary, settings)
style.css             # Warm-neutral Light/Dark tokens and responsive UI styling
DESIGN.md             # Reusable design system tokens, typography scale, and layout rules
test_regression.py    # Live DuckDB/SQLite accuracy, security, and mocked AI regression suite
.streamlit/config.toml
.env.example
requirements.txt
```

## Installation & Virtual Environment Setup

```bash
git clone https://github.com/satyearth/aiagent-text-to-sql.git
cd aiagent-text-to-sql

python -m venv .venv
```

Activate or invoke the `.venv` Python directly:

```powershell
# Windows PowerShell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Optional database drivers (install only if needed):
- PostgreSQL: `.\.venv\Scripts\python.exe -m pip install psycopg[binary]`
- MySQL: `.\.venv\Scripts\python.exe -m pip install pymysql`
- SQL Server: `.\.venv\Scripts\python.exe -m pip install pyodbc`

## API Configuration

1. Copy `.env.example` to `.env` (optional—you can also save keys directly from the UI), or open **Settings -> AI providers** in the app.
2. Select a provider, enter your API key (optional for local Ollama / LM Studio), and click **Save key**.
3. Switch models or providers at any time via the top-left model selector without restarting.

**Credential storage note:** API keys and active provider/model selections are stored locally in `.env` in **plaintext** (not encrypted), masked in the UI with `type="password"`, redacted from errors and saved conversation history, and excluded from Git via `.gitignore`.

## Launch

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

## Example Usage

- `Explore the tables.`
- `What is the total revenue?`
- `Break it down by region.`
- `Show the top 3 products in that region.`
- `Show it as a line chart.`
- `Give me 5 actionable insights from this dataset.`

## Security & Privacy Behavior

- **Read-Only SQL Sandbox:** SQLGlot AST checks restrict execution to a single read-only query, blocking DML/DDL (`INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `CREATE`, `TRUNCATE`, `ATTACH`, `COPY`, `INSTALL`, `LOAD`), dangerous file/network/sleep functions, and system schemas.
- **Resource & Execution Limits:** DuckDB disables external file/network access, locks configuration, and enforces `512MB` memory limit, `2` threads, `15s` query timeout, `1,000`-row display cap, and `16 MB` materialized result cap. SQLite opens in `?mode=ro` URI mode; PostgreSQL/MySQL/MSSQL apply read-only session options.
- **Privacy Controls:** Uploaded datasets remain local. Sample values and query result rows are **disabled by default** in **Settings -> Privacy**. When result sharing is off, concise local deterministic summaries are displayed instead.
- **Cloud Disclosure:** When using cloud AI providers (anything other than local Ollama / LM Studio), your natural-language question, relevant schema metadata (when `Share schema metadata` is enabled), and any explicitly permitted samples/results are transmitted to that provider. Schema/glossary/samples/results are wrapped in `<untrusted_data>` tags to mitigate prompt injection, and AI-generated Python execution is never permitted.

## Verification

Run the local regression suite:

```powershell
.\.venv\Scripts\python.exe -m unittest test_regression.py -v
```

## Known Limitations

- API keys in `.env` rely on OS file permissions rather than at-rest encryption.
- PostgreSQL, MySQL, and SQL Server integrations require external servers and optional drivers; read-only privileges must also be enforced at the database user level.
- Remote DB query result caching defaults to disabled (`remote_cache_ttl = 0`) because external table freshness cannot be reliably guaranteed without polling.
- SQL Server `EXPLAIN` plan inspection is skipped safely because `SET SHOWPLAN_TEXT` mutates session state.
- Static semantic checks catch common column, join-fanout, zero-division, and date mistakes, but cannot guarantee business equivalence for every arbitrary question.
