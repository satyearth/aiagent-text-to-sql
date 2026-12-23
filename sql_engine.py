import hashlib
import io
import json
import re
import threading
import time
import urllib.parse
from collections import OrderedDict, deque
from pathlib import Path
import duckdb
import pandas as pd
import sqlglot
from sqlglot import exp

MAX_ROWS = 1000
MAX_SQL_LENGTH = 10000
QUERY_TIMEOUT_SECONDS = 15
MEMORY_LIMIT = "512MB"
THREADS = 2
MAX_UPLOAD_MB = 100
MAX_RESULT_BYTES = 16 * 1024 * 1024  # 16 MB in-memory cap on materialized results
MAX_CACHE_ENTRIES = 64
MAX_CACHE_BYTES = 8 * 1024 * 1024  # 8 MB cap across cached query results
LOCAL_CACHE_TTL_SECONDS = 300

ALLOWED_TOP_LEVEL = (
    exp.Select,
    exp.Union,
    exp.Intersect,
    exp.Except,
    exp.Subquery,
    exp.Values,
)

FORBIDDEN_NODES = tuple(
    node
    for name in (
        "Insert", "Update", "Delete", "Drop", "Create", "Alter", "TruncateTable",
        "Command", "Copy", "Set", "Pragma", "Attach", "Detach", "LoadData", "Use",
        "Transaction", "Commit", "Rollback", "Merge", "Grant", "Revoke", "Call",
        "Analyze", "Into", "Export", "Import", "Describe", "Show",
    )
    if (node := getattr(exp, name, None)) is not None
)

BLOCKED_FUNCTIONS = {
    "read_csv", "read_csv_auto", "csv_scan", "read_parquet", "parquet_scan",
    "read_json", "read_json_auto", "read_ndjson", "read_ndjson_auto", "json_scan",
    "read_text", "read_blob", "read_xlsx", "excel_scan", "st_read", "glob",
    "read_objects", "sqlite_scan", "sqlite_attach", "postgres_scan",
    "postgres_attach", "mysql_scan", "iceberg_scan", "iceberg_metadata",
    "delta_scan", "http_get", "http_post", "sniff_csv", "query", "query_table",
    "getenv", "current_setting", "duckdb_settings", "duckdb_extensions",
    "duckdb_secrets", "duckdb_databases", "duckdb_functions", "duckdb_tables",
    "duckdb_columns", "duckdb_schemas", "duckdb_views", "duckdb_memories",
    "duckdb_temporary_files", "pragma_database_list", "pragma_table_info",
    "pragma_show", "pragma_version", "pragma_metadata_info", "export_database",
    "import_database", "load", "install", "attach", "detach", "copy",
    "checkpoint", "force_checkpoint", "which_secret", "getvariable", "setvariable",
    # External DB dangerous/file functions
    "load_file", "pg_read_file", "pg_ls_dir", "pg_read_binary_file", "lo_import",
    "lo_export", "xp_cmdshell", "openrowset", "opendatasource", "attach_database",
    "dblink", "dblink_exec", "pg_sleep", "sleep", "waitfor", "benchmark",
}

NONDETERMINISTIC_FUNCTIONS = {
    "random", "rand", "now", "current_timestamp", "current_date", "current_time",
    "localtimestamp", "localtime", "clock_timestamp", "uuid", "gen_random_uuid",
    "newid", "getdate", "sysdate", "today",
}

BLOCKED_SCHEMAS = {"information_schema", "pg_catalog", "system", "temp", "sys", "mysql"}

SQLGLOT_DIALECTS = {
    "duckdb": "duckdb",
    "sqlite": "sqlite",
    "postgresql": "postgres",
    "mysql": "mysql",
    "mssql": "tsql",
}

# Lightweight deterministic abbreviation & synonym map (zero embeddings / zero vector DBs)
_ABBREV_MAP: dict[str, set[str]] = {
    "cust": {"customer", "client", "buyer", "account"},
    "customer": {"cust", "client", "buyer", "account"},
    "client": {"cust", "customer", "account"},
    "ord": {"order", "purchase", "sale", "txn"},
    "order": {"ord", "purchase", "sale", "txn"},
    "dt": {"date", "day", "time", "timestamp"},
    "date": {"dt", "day", "time", "timestamp"},
    "amt": {"amount", "value", "total", "price"},
    "amount": {"amt", "value", "total", "rev", "revenue"},
    "net": {"net", "revenue", "sales", "amount"},
    "rev": {"revenue", "sales", "turnover", "gmv", "income", "amt"},
    "revenue": {"rev", "sales", "turnover", "gmv", "amt"},
    "sales": {"rev", "revenue", "amt", "order"},
    "qty": {"quantity", "units", "count", "volume"},
    "quantity": {"qty", "units", "volume"},
    "prod": {"product", "item", "sku", "goods"},
    "product": {"prod", "item", "sku"},
    "cat": {"category", "group", "type", "class"},
    "category": {"cat", "group", "type", "class"},
    "reg": {"region", "territory", "area", "zone", "geo"},
    "region": {"reg", "territory", "area", "zone"},
    "dept": {"department", "division", "team"},
    "department": {"dept", "division", "team"},
    "emp": {"employee", "staff", "worker", "rep"},
    "employee": {"emp", "staff", "rep"},
    "inv": {"invoice", "bill", "receipt"},
    "invoice": {"inv", "bill"},
    "txn": {"transaction", "payment", "order", "ord"},
    "transaction": {"txn", "payment", "order"},
    "acct": {"account", "customer", "cust"},
    "num": {"number", "count", "cnt", "id"},
    "cnt": {"count", "number", "num", "total"},
    "avg": {"average", "mean"},
    "pct": {"percent", "percentage", "ratio", "rate", "share"},
    "disc": {"discount", "markdown", "rebate"},
    "yr": {"year", "annual"},
    "mo": {"month", "monthly"},
    "qtr": {"quarter", "quarterly"},
    "id": {"identifier", "key", "code"},
    "prof": {"profit", "margin", "earnings"},
    "profit": {"prof", "margin", "earnings", "net"},
    "loc": {"location", "city", "state", "country", "region"},
    "addr": {"address", "location"},
    "stat": {"status", "state"},
}


# --- Bounded Local LRU + TTL Cache (stdlib only, no Redis) ---
class BoundedCache:
    """Thread-safe bounded LRU + TTL cache scoped by explicit caller keys."""

    def __init__(self, max_entries: int = MAX_CACHE_ENTRIES, max_bytes: int = MAX_CACHE_BYTES):
        self.max_entries = max_entries
        self.max_bytes = max_bytes
        self._items: OrderedDict[str, tuple[float, int, object]] = OrderedDict()
        self._total_bytes = 0
        self._lock = threading.Lock()
        self.hits = 0
        self.misses = 0

    def get(self, key: str) -> object | None:
        now = time.monotonic()
        with self._lock:
            entry = self._items.get(key)
            if entry is None:
                self.misses += 1
                return None
            expires_at, size_bytes, value = entry
            if expires_at <= now:
                self._items.pop(key, None)
                self._total_bytes -= size_bytes
                self.misses += 1
                return None
            self._items.move_to_end(key)
            self.hits += 1
            return value

    def set(self, key: str, value: object, ttl_seconds: int = LOCAL_CACHE_TTL_SECONDS, size_bytes: int = 0) -> None:
        if ttl_seconds <= 0 or size_bytes > self.max_bytes:
            return
        expires_at = time.monotonic() + ttl_seconds
        with self._lock:
            old = self._items.pop(key, None)
            if old is not None:
                self._total_bytes -= old[1]
            while self._items and (len(self._items) >= self.max_entries or self._total_bytes + size_bytes > self.max_bytes):
                _, (_, evicted_bytes, _) = self._items.popitem(last=False)
                self._total_bytes -= evicted_bytes
            self._items[key] = (expires_at, size_bytes, value)
            self._total_bytes += size_bytes

    def invalidate_prefix(self, prefix: str) -> None:
        with self._lock:
            keys = [k for k in self._items if k.startswith(prefix)]
            for k in keys:
                _, size_bytes, _ = self._items.pop(k)
                self._total_bytes -= size_bytes

    def clear(self) -> None:
        with self._lock:
            self._items.clear()
            self._total_bytes = 0

    def stats(self) -> dict:
        with self._lock:
            return {
                "entries": len(self._items),
                "bytes": self._total_bytes,
                "hits": self.hits,
                "misses": self.misses,
            }


QUERY_CACHE = BoundedCache()
SCHEMA_CACHE = BoundedCache(max_entries=16, max_bytes=2 * 1024 * 1024)


def make_query_cache_key(
    source_id: str,
    dialect: str,
    data_version: str,
    sql: str,
    scope: str = "default",
) -> str:
    norm_sql = re.sub(r"\s+", " ", (sql or "").strip().rstrip(";")).lower()
    digest = hashlib.sha256(f"{scope}|{source_id}|{dialect}|{data_version}|{norm_sql}".encode("utf-8")).hexdigest()[:24]
    return f"{source_id}:{digest}"


def is_nondeterministic_sql(sql: str, dialect: str = "duckdb") -> bool:
    """Return True if query uses time/random/UUID functions that must bypass result caching."""
    try:
        tree = sqlglot.parse_one(sql.strip().rstrip(";"), read=SQLGLOT_DIALECTS.get(dialect.lower(), "duckdb"))
        for node in tree.walk():
            fn = _extract_function_name(node)
            if fn and fn in NONDETERMINISTIC_FUNCTIONS:
                return True
    except Exception:
        return True
    return False


def estimate_df_bytes(df: pd.DataFrame) -> int:
    try:
        return int(df.memory_usage(index=True, deep=False).sum())
    except Exception:
        return 0


def clean_identifier(name: str, fallback: str = "col") -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_]+", "_", str(name).strip().lower()).strip("_")
    if not cleaned:
        cleaned = fallback
    if cleaned[0].isdigit():
        cleaned = f"t_{cleaned}"
    return cleaned


def deduplicate_name(name: str, existing: set[str]) -> str:
    if name not in existing:
        existing.add(name)
        return name
    i = 2
    while f"{name}_{i}" in existing:
        i += 1
    unique = f"{name}_{i}"
    existing.add(unique)
    return unique


def sanitize_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    used: set[str] = set()
    df.columns = [
        deduplicate_name(clean_identifier(col, fallback=f"col_{i + 1}"), used)
        for i, col in enumerate(df.columns)
    ]
    return df


def _load_json_buffer(buffer: io.BytesIO) -> pd.DataFrame:
    raw = buffer.read()
    text = raw.decode("utf-8", errors="replace").strip()
    if not text:
        return pd.DataFrame()
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return pd.read_json(io.StringIO(text), lines=True)
    if isinstance(parsed, list):
        return pd.json_normalize(parsed)
    if isinstance(parsed, dict):
        for val in parsed.values():
            if isinstance(val, list) and val and isinstance(val[0], dict):
                return pd.json_normalize(val)
        return pd.json_normalize([parsed])
    return pd.DataFrame({"value": [parsed]})


def load_uploaded_files(uploaded_files, existing_names: set[str] | None = None) -> dict[str, pd.DataFrame]:
    tables: dict[str, pd.DataFrame] = {}
    used_names: set[str] = set(existing_names or ())

    for file in uploaded_files:
        raw_bytes = file.getvalue()
        if len(raw_bytes) > MAX_UPLOAD_MB * 1024 * 1024:
            raise ValueError(f"'{file.name}' exceeds the {MAX_UPLOAD_MB} MB upload limit.")

        ext = file.name.rsplit(".", 1)[-1].lower() if "." in file.name else ""
        base_name = file.name.rsplit(".", 1)[0] if "." in file.name else file.name
        buffer = io.BytesIO(raw_bytes)

        if ext == "csv":
            df = pd.read_csv(buffer)
            tables[deduplicate_name(clean_identifier(base_name, "dataset"), used_names)] = sanitize_dataframe(df)
        elif ext == "tsv":
            df = pd.read_csv(buffer, sep="\t")
            tables[deduplicate_name(clean_identifier(base_name, "dataset"), used_names)] = sanitize_dataframe(df)
        elif ext in ("xlsx", "xls"):
            sheets = pd.read_excel(buffer, sheet_name=None)
            if len(sheets) == 1:
                only_df = next(iter(sheets.values()))
                tables[deduplicate_name(clean_identifier(base_name, "dataset"), used_names)] = sanitize_dataframe(only_df)
            else:
                for sheet_name, sheet_df in sheets.items():
                    if sheet_df.empty and len(sheet_df.columns) == 0:
                        continue
                    tables[deduplicate_name(clean_identifier(f"{base_name}_{sheet_name}", "sheet"), used_names)] = sanitize_dataframe(sheet_df)
        elif ext == "parquet":
            df = pd.read_parquet(buffer)
            tables[deduplicate_name(clean_identifier(base_name, "dataset"), used_names)] = sanitize_dataframe(df)
        elif ext == "json":
            df = _load_json_buffer(buffer)
            tables[deduplicate_name(clean_identifier(base_name, "dataset"), used_names)] = sanitize_dataframe(df)
        else:
            raise ValueError(f"Unsupported file type for '{file.name}'. Use CSV, TSV, Excel (.xlsx), Parquet, or JSON.")

    return tables


def build_duckdb_connection(tables: dict[str, pd.DataFrame]) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(":memory:")
    con.execute(f"SET memory_limit = '{MEMORY_LIMIT}'")
    con.execute(f"SET threads = {THREADS}")
    con.execute("SET max_temp_directory_size = '0B'")
    con.execute("SET autoload_known_extensions = false")
    con.execute("SET autoinstall_known_extensions = false")
    con.execute("SET enable_external_access = false")
    con.execute("SET lock_configuration = true")

    for table_name, df in tables.items():
        tmp_name = f"__upload_{table_name}"
        con.register(tmp_name, df)
        quoted = '"' + table_name.replace('"', '""') + '"'
        con.execute(f'CREATE TABLE {quoted} AS SELECT * FROM "{tmp_name}"')
        con.unregister(tmp_name)

    return con


def connect_external_db(db_type: str, config: dict) -> dict:
    db_type = db_type.lower().strip()
    if db_type == "sqlite":
        path_str = str(config.get("path", "")).strip()
        path = Path(path_str)
        if not path.exists() or not path.is_file():
            raise ValueError(f"SQLite file not found: {path_str}")
        import sqlite3

        uri = f"file:{urllib.parse.quote(str(path.resolve()))}?mode=ro"
        con = sqlite3.connect(uri, uri=True, check_same_thread=False, timeout=QUERY_TIMEOUT_SECONDS)
        return _introspect_sqlite(con, path.name)

    if db_type == "duckdb":
        path_str = str(config.get("path", "")).strip()
        path = Path(path_str)
        if not path.exists() or not path.is_file():
            raise ValueError(f"DuckDB file not found: {path_str}")
        con = duckdb.connect(str(path.resolve()), read_only=True)
        con.execute(f"SET memory_limit = '{MEMORY_LIMIT}'")
        con.execute(f"SET threads = {THREADS}")
        con.execute("SET enable_external_access = false")
        con.execute("SET lock_configuration = true")
        return _introspect_duckdb_file(con, path.name)

    if db_type in ("postgresql", "mysql", "mssql"):
        return _connect_sqlalchemy_ro(db_type, config)

    raise ValueError(f"Unsupported database type: {db_type}")


def _introspect_sqlite(con, label: str) -> dict:
    tables_rows = con.execute(
        "SELECT name FROM sqlite_master WHERE type IN ('table', 'view') AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall()
    table_names = [r[0] for r in tables_rows]
    schema_meta: dict[str, list[dict]] = {}
    row_counts: dict[str, int] = {}
    verified_rels: list[dict] = []

    for tbl in table_names:
        quoted = '"' + tbl.replace('"', '""') + '"'
        cols = con.execute(f"PRAGMA table_info({quoted})").fetchall()
        schema_meta[tbl] = [
            {
                "column": c[1],
                "type": c[2] or "TEXT",
                "nullable": not bool(c[3]),
                "primary_key": bool(c[5]),
                "description": "",
                "schema": "main",
            }
            for c in cols
        ]
        try:
            row_counts[tbl] = int(con.execute(f"SELECT COUNT(*) FROM {quoted}").fetchone()[0])
        except Exception:
            row_counts[tbl] = -1

        # Group composite foreign keys by FK id (c[0])
        fk_groups: dict[int, list[tuple]] = {}
        for fk in con.execute(f"PRAGMA foreign_key_list({quoted})").fetchall():
            fk_groups.setdefault(fk[0], []).append(fk)
        for fk_list in fk_groups.values():
            fk_list.sort(key=lambda r: r[1])
            src_cols = [r[3] for r in fk_list]
            dst_cols = [r[4] for r in fk_list]
            dst_tbl = fk_list[0][2]
            pk_set = {c["column"] for c in schema_meta[tbl] if c["primary_key"]}
            cardinality = "1:1" if (set(src_cols) == pk_set and pk_set) else "N:1"
            for sc, dc in zip(src_cols, dst_cols):
                verified_rels.append(
                    {
                        "from_table": tbl,
                        "from_column": sc,
                        "to_table": dst_tbl,
                        "to_column": dc,
                        "kind": "verified",
                        "cardinality": cardinality,
                        "composite": len(src_cols) > 1,
                        "composite_cols": list(zip(src_cols, dst_cols)) if len(src_cols) > 1 else [],
                    }
                )

    return {
        "kind": "db",
        "dialect": "sqlite",
        "label": label,
        "conn": con,
        "tables": table_names,
        "schema_meta": schema_meta,
        "row_counts": row_counts,
        "verified_relationships": verified_rels,
        "source_id": f"sqlite:{label}",
    }


def _introspect_duckdb_file(con: duckdb.DuckDBPyConnection, label: str) -> dict:
    rows = con.execute(
        "SELECT table_name FROM information_schema.tables WHERE table_schema = 'main' ORDER BY table_name"
    ).fetchall()
    table_names = [r[0] for r in rows]
    schema_meta: dict[str, list[dict]] = {}
    row_counts: dict[str, int] = {}
    for tbl in table_names:
        quoted = '"' + tbl.replace('"', '""') + '"'
        cols = con.execute(f"DESCRIBE {quoted}").fetchall()
        schema_meta[tbl] = [
            {
                "column": c[0],
                "type": c[1],
                "nullable": str(c[2]).upper() != "NO" if len(c) > 2 else True,
                "primary_key": str(c[3]).upper() == "PRI" if len(c) > 3 else False,
                "description": "",
                "schema": "main",
            }
            for c in cols
        ]
        try:
            row_counts[tbl] = int(con.execute(f"SELECT COUNT(*) FROM {quoted}").fetchone()[0])
        except Exception:
            row_counts[tbl] = -1
    return {
        "kind": "db",
        "dialect": "duckdb",
        "label": label,
        "conn": con,
        "tables": table_names,
        "schema_meta": schema_meta,
        "row_counts": row_counts,
        "verified_relationships": [],
        "source_id": f"duckdb:{label}",
    }


def _connect_sqlalchemy_ro(db_type: str, config: dict) -> dict:
    from sqlalchemy import create_engine, inspect, text
    from sqlalchemy.engine import URL

    host = str(config.get("host", "localhost")).strip()
    database = str(config.get("database", "")).strip()
    username = str(config.get("username", "")).strip()
    password = str(config.get("password", ""))
    port = int(config["port"]) if config.get("port") else None
    if not database:
        raise ValueError("Database name is required.")

    connect_args: dict = {}
    if db_type == "postgresql":
        try:
            import psycopg  # noqa: F401
            driver = "postgresql+psycopg"
        except ImportError:
            try:
                import psycopg2  # noqa: F401
                driver = "postgresql+psycopg2"
            except ImportError as exc:
                raise ImportError("PostgreSQL requires psycopg or psycopg2-binary (pip install psycopg[binary]).") from exc
        connect_args = {"options": "-c default_transaction_read_only=on", "connect_timeout": 10}
        port = port or 5432
    elif db_type == "mysql":
        try:
            import pymysql  # noqa: F401
            driver = "mysql+pymysql"
        except ImportError as exc:
            raise ImportError("MySQL requires pymysql (pip install pymysql).") from exc
        connect_args = {"connect_timeout": 10, "read_timeout": QUERY_TIMEOUT_SECONDS}
        port = port or 3306
    else:
        try:
            import pyodbc  # noqa: F401
            driver = "mssql+pyodbc"
        except ImportError as exc:
            raise ImportError("SQL Server requires pyodbc (pip install pyodbc).") from exc
        odbc_driver = str(config.get("odbc_driver", "ODBC Driver 17 for SQL Server")).strip()
        port = port or 1433
        url = URL.create(
            driver, username=username or None, password=password or None, host=host, port=port,
            database=database, query={"driver": odbc_driver, "ApplicationIntent": "ReadOnly"},
        )
        engine = create_engine(url, pool_size=2, max_overflow=2, pool_pre_ping=True, connect_args={"timeout": 10})
        return _introspect_sqlalchemy(engine, db_type, f"{host}/{database}", text, inspect)

    url = URL.create(
        driver, username=username or None, password=password or None, host=host, port=port, database=database,
    )
    engine = create_engine(url, pool_size=2, max_overflow=2, pool_pre_ping=True, connect_args=connect_args)
    return _introspect_sqlalchemy(engine, db_type, f"{host}/{database}", text, inspect)


def _introspect_sqlalchemy(engine, db_type: str, label: str, text, inspect) -> dict:
    with engine.connect() as conn:
        if db_type == "mysql":
            conn.execute(text("SET SESSION TRANSACTION READ ONLY"))
        conn.execute(text("SELECT 1"))

    inspector = inspect(engine)
    default_schema = getattr(inspector, "default_schema_name", "") or ""
    table_names = sorted(inspector.get_table_names() + inspector.get_view_names())
    schema_meta: dict[str, list[dict]] = {}
    verified_rels: list[dict] = []

    for tbl in table_names:
        cols = inspector.get_columns(tbl)
        try:
            pk_cols = set(inspector.get_pk_constraint(tbl).get("constrained_columns") or [])
        except Exception:
            pk_cols = set()
        schema_meta[tbl] = [
            {
                "column": c["name"],
                "type": str(c["type"]),
                "nullable": bool(c.get("nullable", True)),
                "primary_key": c["name"] in pk_cols,
                "description": str(c.get("comment") or ""),
                "schema": default_schema,
            }
            for c in cols
        ]
        try:
            for fk in inspector.get_foreign_keys(tbl):
                ref_table = fk.get("referred_table")
                src_cols = fk.get("constrained_columns") or []
                ref_cols = fk.get("referred_columns") or []
                if not ref_table or not src_cols:
                    continue
                is_comp = len(src_cols) > 1
                cardinality = "1:1" if (set(src_cols) == pk_cols and pk_cols) else "N:1"
                for sc, rc in zip(src_cols, ref_cols):
                    verified_rels.append(
                        {
                            "from_table": tbl,
                            "from_column": sc,
                            "to_table": ref_table,
                            "to_column": rc,
                            "kind": "verified",
                            "cardinality": cardinality,
                            "composite": is_comp,
                            "composite_cols": list(zip(src_cols, ref_cols)) if is_comp else [],
                        }
                    )
        except Exception:
            pass

    return {
        "kind": "db",
        "dialect": db_type,
        "label": label,
        "conn": engine,
        "tables": table_names,
        "schema_meta": schema_meta,
        "row_counts": {t: -1 for t in table_names},
        "verified_relationships": verified_rels,
        "source_id": f"{db_type}:{label}",
    }


def close_source(source: dict | None) -> None:
    if not source:
        return
    sid = source.get("source_id")
    if sid:
        QUERY_CACHE.invalidate_prefix(f"{sid}:")
        SCHEMA_CACHE.invalidate_prefix(f"{sid}:")
    conn = source.get("conn")
    try:
        if conn is None:
            return
        if hasattr(conn, "dispose"):
            conn.dispose()
        elif hasattr(conn, "close"):
            conn.close()
    except Exception:
        pass


def _infer_cardinality(src_df: pd.DataFrame | None, src_col: str, dst_df: pd.DataFrame | None, dst_col: str) -> str:
    """Infer 1:1, 1:N, N:1, or M:N relationship cardinality from local DataFrame uniqueness."""
    if src_df is None or dst_df is None or src_col not in src_df.columns or dst_col not in dst_df.columns:
        return "unknown"
    s_non_null = src_df[src_col].dropna()
    d_non_null = dst_df[dst_col].dropna()
    if s_non_null.empty or d_non_null.empty:
        return "unknown"
    s_uniq = bool(s_non_null.is_unique)
    d_uniq = bool(d_non_null.is_unique)
    if s_uniq and d_uniq:
        return "1:1"
    if not s_uniq and d_uniq:
        return "N:1"
    if s_uniq and not d_uniq:
        return "1:N"
    return "M:N"


def detect_bridge_tables(schema_meta: dict[str, list[dict]], relationships: list[dict]) -> set[str]:
    """Identify likely many-to-many bridge/junction tables (order-independent for inferred edges)."""
    fk_targets_by_tbl: dict[str, set[str]] = {}
    for r in relationships:
        if r.get("kind") == "verified":
            fk_targets_by_tbl.setdefault(r["from_table"], set()).add(r["to_table"])
        else:
            fk_targets_by_tbl.setdefault(r["from_table"], set()).add(r["to_table"])
            fk_targets_by_tbl.setdefault(r["to_table"], set()).add(r["from_table"])
    bridges: set[str] = set()
    for tbl, cols in schema_meta.items():
        targets = fk_targets_by_tbl.get(tbl, set())
        id_cols = [c for c in cols if c["column"].lower().endswith("_id")]
        if len(targets) >= 2 and len(cols) <= max(4, len(id_cols) + 2):
            bridges.add(tbl)
    return bridges


def detect_relationships(
    schema_meta: dict[str, list[dict]],
    verified: list[dict] | None = None,
    tables: dict[str, pd.DataFrame] | None = None,
) -> list[dict]:
    """Return verified FK relationships plus inferred ID-name relationships with cardinality."""
    rels: list[dict] = []
    seen = set()
    for r in verified or []:
        key = (r["from_table"].lower(), r["from_column"].lower(), r["to_table"].lower(), r["to_column"].lower())
        if key not in seen:
            seen.add(key)
            entry = dict(r)
            entry.setdefault("cardinality", "unknown")
            entry.setdefault("composite", False)
            rels.append(entry)

    tbl_names = list(schema_meta.keys())
    col_map = {t: {c["column"].lower(): c["column"] for c in cols} for t, cols in schema_meta.items()}

    for src in tbl_names:
        for col_low, col_orig in col_map[src].items():
            if not col_low.endswith("_id"):
                continue
            for dst in tbl_names:
                if src == dst:
                    continue
                if col_low in col_map[dst]:
                    dst_col = col_map[dst][col_low]
                    key = (src.lower(), col_low, dst.lower(), col_low)
                    rev = (dst.lower(), col_low, src.lower(), col_low)
                    if key not in seen and rev not in seen:
                        seen.add(key)
                        card = _infer_cardinality(
                            tables.get(src) if tables else None,
                            col_orig,
                            tables.get(dst) if tables else None,
                            dst_col,
                        )
                        rels.append(
                            {
                                "from_table": src,
                                "from_column": col_orig,
                                "to_table": dst,
                                "to_column": dst_col,
                                "kind": "inferred",
                                "cardinality": card,
                                "composite": False,
                            }
                        )
    return rels


def find_ambiguous_join_pairs(relationships: list[dict]) -> list[tuple[str, str, int]]:
    """Detect table pairs connected by multiple distinct non-composite join columns."""
    pair_cols: dict[tuple[str, str], set[tuple[str, str]]] = {}
    for r in relationships:
        if r.get("composite"):
            continue
        a, b = sorted((r["from_table"], r["to_table"]))
        pair_cols.setdefault((a, b), set()).add((r["from_column"], r["to_column"]))
    return [(a, b, len(cols)) for (a, b), cols in pair_cols.items() if len(cols) >= 2]


def _clean_meta_text(value: str) -> str:
    return re.sub(r"[\r\n\t]+", " ", str(value))[:120]


def _expand_tokens(tokens: set[str]) -> set[str]:
    expanded = set(tokens)
    for tok in tokens:
        expanded.update(_ABBREV_MAP.get(tok, ()))
    return expanded


def _shortest_bridge_path(
    seed_tables: set[str],
    relationships: list[dict],
    max_hops: int = 2,
) -> set[str]:
    """BFS across relationship graph to pull in bridge tables connecting selected tables."""
    if len(seed_tables) < 2 or not relationships:
        return set()
    adj: dict[str, set[str]] = {}
    for r in relationships:
        adj.setdefault(r["from_table"], set()).add(r["to_table"])
        adj.setdefault(r["to_table"], set()).add(r["from_table"])

    bridges: set[str] = set()
    seeds = list(seed_tables)
    for i in range(len(seeds)):
        start = seeds[i]
        targets = set(seeds[i + 1 :])
        q = deque([(start, [start])])
        visited = {start}
        while q:
            node, path = q.popleft()
            if len(path) - 1 >= max_hops:
                continue
            for nxt in adj.get(node, ()):
                if nxt in visited:
                    continue
                new_path = path + [nxt]
                if nxt in targets and len(new_path) > 2:
                    bridges.update(new_path[1:-1])
                visited.add(nxt)
                q.append((nxt, new_path))
    return bridges


def select_relevant_schema(
    question: str,
    schema_meta: dict[str, list[dict]],
    relationships: list[dict],
    row_counts: dict[str, int] | None = None,
    max_tables: int = 8,
    include_samples: bool = False,
    tables: dict[str, pd.DataFrame] | None = None,
    glossary: list[dict] | None = None,
    expand: bool = False,
    compact: bool = False,
) -> tuple[str, list[str]]:
    """Semantic schema linking with abbreviations, synonyms, bridge tables & compression."""
    all_tables = list(schema_meta.keys())
    effective_max = len(all_tables) if (expand or len(all_tables) <= max_tables) else max_tables

    if len(all_tables) <= effective_max:
        selected = all_tables
    else:
        raw_tokens = {tok for tok in re.findall(r"[a-z0-9]+", (question or "").lower()) if len(tok) >= 2}
        q_tokens = _expand_tokens(raw_tokens)
        # Include tokens from matching glossary entries
        for g in glossary or []:
            term_toks = set(re.findall(r"[a-z0-9]+", str(g.get("term", "")).lower()))
            if term_toks and (term_toks & raw_tokens):
                q_tokens.update(re.findall(r"[a-z0-9]+", str(g.get("expression", "")).lower()))

        scored: list[tuple[int, str]] = []
        for tbl in all_tables:
            score = 0
            tbl_parts = set(re.findall(r"[a-z0-9]+", tbl.lower()))
            if tbl.lower() in raw_tokens or (tbl_parts & raw_tokens):
                score += 6
            elif tbl_parts & q_tokens:
                score += 3
            for col in schema_meta[tbl]:
                c_parts = set(re.findall(r"[a-z0-9]+", col["column"].lower()))
                desc_parts = set(re.findall(r"[a-z0-9]+", str(col.get("description", "")).lower()))
                if col["column"].lower() in raw_tokens or (c_parts & raw_tokens):
                    score += 3
                elif c_parts & q_tokens or (desc_parts & raw_tokens):
                    score += 2
            scored.append((score, tbl))

        scored.sort(key=lambda item: (-item[0], item[1].lower()))
        chosen = {tbl for sc, tbl in scored[: max(1, effective_max - 2)] if sc > 0}
        if not chosen:
            chosen = set(all_tables[:effective_max])

        # Pull in bridge tables linking chosen tables
        chosen.update(_shortest_bridge_path(chosen, relationships, max_hops=2))
        if len(chosen) < effective_max:
            for r in relationships:
                if len(chosen) >= effective_max:
                    break
                if r["from_table"] in chosen:
                    chosen.add(r["to_table"])
                elif r["to_table"] in chosen:
                    chosen.add(r["from_table"])
        selected = [t for t in all_tables if t in chosen][:effective_max]

    selected_set = set(selected)
    lines: list[str] = []
    counts = row_counts or {}
    ambiguous_pairs = find_ambiguous_join_pairs(
        [r for r in relationships if r["from_table"] in selected_set and r["to_table"] in selected_set]
    )
    bridge_tables = detect_bridge_tables(schema_meta, relationships)

    for tbl in selected:
        rc = counts.get(tbl, len(tables[tbl]) if tables and tbl in tables else -1)
        rc_text = f" ({rc:,} rows)" if rc >= 0 else ""
        ns = schema_meta[tbl][0].get("schema", "") if schema_meta[tbl] else ""
        ns_prefix = f"{ns}." if ns and ns != "main" else ""
        is_case_sensitive = tbl != tbl.lower() or " " in tbl
        tbl_disp = f'"{tbl}"' if is_case_sensitive else _clean_meta_text(tbl)
        bridge_note = " [bridge]" if tbl in bridge_tables else ""
        lines.append(f"Table: {ns_prefix}{tbl_disp}{rc_text}{bridge_note}")
        for col in schema_meta[tbl]:
            c_name = col["column"]
            c_disp = f'"{c_name}"' if (c_name != c_name.lower() or " " in c_name) else _clean_meta_text(c_name)
            if compact:
                pk_flag = " PK" if col.get("primary_key") else ""
                lines.append(f"  - {c_disp} ({_clean_meta_text(col['type'])}{pk_flag})")
                continue
            flags = []
            if col.get("primary_key"):
                flags.append("PK")
            if col.get("nullable") is False:
                flags.append("NOT NULL")
            flag_str = f" [{', '.join(flags)}]" if flags else ""
            desc = f" -- {_clean_meta_text(col['description'])}" if col.get("description") else ""
            sample_str = ""
            if include_samples and tables and tbl in tables and c_name in tables[tbl].columns:
                samples = (
                    tables[tbl][c_name]
                    .dropna()
                    .astype(str)
                    .map(lambda s: _clean_meta_text(s[:40] + ("..." if len(s) > 40 else "")))
                    .unique()[:3]
                    .tolist()
                )
                if samples:
                    sample_str = f" -- e.g. {', '.join(repr(s) for s in samples)}"
            lines.append(f"  - {c_disp} ({_clean_meta_text(col['type'])}){flag_str}{desc}{sample_str}")
        lines.append("")

    rel_lines = [
        r for r in relationships
        if r["from_table"] in selected_set and r["to_table"] in selected_set
    ]
    if rel_lines:
        lines.append("Relationships:")
        for r in rel_lines[:25]:
            tag = "verified FK" if r["kind"] == "verified" else "inferred"
            card = r.get("cardinality", "unknown")
            comp = " composite" if r.get("composite") else ""
            lines.append(
                f"  - {r['from_table']}.{r['from_column']} = {r['to_table']}.{r['to_column']} ({tag}, {card}{comp})"
            )

    if ambiguous_pairs:
        lines.append("Ambiguous join paths:")
        for a, b, cnt in ambiguous_pairs:
            lines.append(f"  - {a} <-> {b} has {cnt} possible join keys; choose carefully.")

    if len(all_tables) > len(selected):
        lines.append(f"Note: Showing {len(selected)} of {len(all_tables)} tables (selected for relevance).")

    return "\n".join(lines).strip(), selected


def get_schema_info(
    con: duckdb.DuckDBPyConnection | None,
    tables: dict[str, pd.DataFrame],
    include_samples: bool = False,
    db_source: dict | None = None,
    cache_key: str = "",
) -> tuple[str, dict[str, list[dict]], list[dict]]:
    """Build (and optionally cache) schema metadata, labeled relationships, and compact text."""
    if cache_key and not include_samples:
        cached = SCHEMA_CACHE.get(cache_key)
        if cached is not None:
            return cached  # type: ignore[return-value]

    metadata: dict[str, list[dict]] = {}
    verified_rels: list[dict] = []
    counts: dict[str, int] = {}

    if db_source and db_source.get("kind") == "db":
        metadata = db_source["schema_meta"]
        verified_rels = db_source.get("verified_relationships", [])
        counts = db_source.get("row_counts", {})
    else:
        for table_name, df in tables.items():
            quoted = '"' + table_name.replace('"', '""') + '"'
            if con is not None:
                col_rows = con.execute(f"DESCRIBE {quoted}").fetchall()
                cols = [
                    {
                        "column": r[0],
                        "type": r[1],
                        "nullable": str(r[2]).upper() != "NO" if len(r) > 2 else True,
                        "primary_key": str(r[3]).upper() == "PRI" if len(r) > 3 else False,
                        "description": "",
                        "schema": "main",
                    }
                    for r in col_rows
                ]
            else:
                cols = [
                    {"column": c, "type": str(df[c].dtype), "nullable": True, "primary_key": False, "description": "", "schema": "main"}
                    for c in df.columns
                ]
            metadata[table_name] = cols
            counts[table_name] = len(df)

    relationships = detect_relationships(
        metadata,
        verified_rels,
        tables=None if (db_source and db_source.get("kind") == "db") else tables,
    )
    schema_text, _ = select_relevant_schema(
        question="",
        schema_meta=metadata,
        relationships=relationships,
        row_counts=counts,
        max_tables=len(metadata) or 8,
        include_samples=include_samples,
        tables=tables if not (db_source and db_source.get("kind") == "db") else None,
    )
    result = (schema_text, metadata, relationships)
    if cache_key and not include_samples:
        SCHEMA_CACHE.set(cache_key, result, ttl_seconds=600, size_bytes=len(schema_text) * 4 + 1024)
    return result


def validate_glossary_expression(expr_text: str, dialect: str = "duckdb") -> tuple[bool, str]:
    """Validate a user-defined business glossary SQL expression is read-only and safe."""
    text = (expr_text or "").strip()
    if not text:
        return False, "Expression cannot be empty."
    if len(text) > 500:
        return False, "Expression exceeds 500 characters."
    if ";" in text:
        return False, "Semicolons are not allowed in glossary expressions."
    sqlglot_dialect = SQLGLOT_DIALECTS.get(dialect.lower(), "duckdb")
    try:
        wrapped = sqlglot.parse_one(f"SELECT {text}", read=sqlglot_dialect)
    except sqlglot.errors.SqlglotError as exc:
        return False, f"Invalid SQL expression: {exc}"
    for node in wrapped.walk():
        if FORBIDDEN_NODES and isinstance(node, FORBIDDEN_NODES):
            return False, f"Disallowed operation in glossary expression: {type(node).__name__}."
        fn = _extract_function_name(node)
        if fn and fn in BLOCKED_FUNCTIONS:
            return False, f"Disallowed function in glossary expression: {fn}()."
        if isinstance(node, exp.Subquery):
            return False, "Subqueries are not allowed in glossary expressions."
    return True, text


def _extract_function_name(node: exp.Expression) -> str | None:
    if isinstance(node, exp.Anonymous):
        return node.name.lower()
    if isinstance(node, exp.Func):
        sql_name = node.sql_name()
        if sql_name:
            return sql_name.lower()
    return None


def validate_sql(sql: str, allowed_tables: set[str], dialect: str = "duckdb") -> tuple[bool, str]:
    """Validate that SQL is a single, safe, read-only query in the target dialect."""
    if not sql or not sql.strip():
        return False, "SQL query is empty."

    cleaned = sql.strip().rstrip(";").strip()
    if len(cleaned) > MAX_SQL_LENGTH:
        return False, f"SQL query exceeds the {MAX_SQL_LENGTH:,} character safety limit."

    sqlglot_dialect = SQLGLOT_DIALECTS.get(dialect.lower(), "duckdb")
    try:
        statements = sqlglot.parse(cleaned, read=sqlglot_dialect)
    except sqlglot.errors.TokenError as exc:
        return False, f"SQL tokenizing error: {exc}"
    except sqlglot.errors.ParseError as exc:
        return False, f"SQL syntax error: {exc}"
    except sqlglot.errors.SqlglotError as exc:
        return False, f"SQL validation error: {exc}"

    statements = [s for s in statements if s is not None]
    if len(statements) != 1:
        return False, "Only a single read-only SQL statement is allowed."

    tree = statements[0]
    if not isinstance(tree, ALLOWED_TOP_LEVEL):
        return False, f"Only read-only SELECT queries are allowed (got {type(tree).__name__})."

    for node in tree.walk():
        if FORBIDDEN_NODES and isinstance(node, FORBIDDEN_NODES):
            return False, f"Disallowed SQL operation detected: {type(node).__name__}."
        func_name = _extract_function_name(node)
        if func_name and func_name in BLOCKED_FUNCTIONS:
            return False, f"Disallowed SQL function: {func_name}()."
        node_cls = type(node).__name__.lower()
        if node_cls.startswith(("readcsv", "readparquet", "readjson", "glob")):
            return False, f"Disallowed file-access expression: {type(node).__name__}."

    cte_names = {
        cte.alias_or_name.lower()
        for cte in tree.find_all(exp.CTE)
        if cte.alias_or_name
    }
    allowed_lower = {t.lower() for t in allowed_tables}

    for tbl in tree.find_all(exp.Table):
        schema_name = (tbl.db or "").lower()
        if schema_name in BLOCKED_SCHEMAS:
            return False, f"Access to schema '{tbl.db}' is not allowed."
        if isinstance(tbl.this, exp.Identifier):
            tbl_name = tbl.name.lower()
            if not tbl_name:
                continue
            if tbl_name not in allowed_lower and tbl_name not in cte_names:
                return (
                    False,
                    f"Unknown or disallowed table '{tbl.name}'. Available tables: {', '.join(sorted(allowed_tables))}.",
                )
        elif tbl.this is not None:
            inner_name = _extract_function_name(tbl.this)
            if inner_name and inner_name in BLOCKED_FUNCTIONS:
                return False, f"Disallowed table function: {inner_name}()."

    return True, cleaned


def verify_sql_semantics(
    sql: str,
    schema_meta: dict[str, list[dict]],
    relationships: list[dict],
    dialect: str = "duckdb",
) -> tuple[list[str], list[str]]:
    """Deterministic semantic SQL verification returning (definite_errors, heuristic_warnings)."""
    errors: list[str] = []
    warnings: list[str] = []
    sqlglot_dialect = SQLGLOT_DIALECTS.get(dialect.lower(), "duckdb")
    try:
        tree = sqlglot.parse_one(sql.strip().rstrip(";"), read=sqlglot_dialect)
    except Exception:
        return errors, warnings

    tbl_cols_lower = {
        t.lower(): {c["column"].lower() for c in cols}
        for t, cols in schema_meta.items()
    }
    tbl_types_lower = {
        t.lower(): {c["column"].lower(): str(c["type"]).upper() for c in cols}
        for t, cols in schema_meta.items()
    }
    cte_names = {c.alias_or_name.lower() for c in tree.find_all(exp.CTE) if c.alias_or_name}

    # Build alias -> real table map (only for top-level / non-CTE tables)
    alias_map: dict[str, str] = {}
    referenced_real_tables: list[str] = []
    for tbl in tree.find_all(exp.Table):
        if isinstance(tbl.this, exp.Identifier):
            real = tbl.name.lower()
            if real in tbl_cols_lower:
                referenced_real_tables.append(real)
                alias_map[tbl.alias_or_name.lower()] = real
                alias_map[real] = real

    # 1. Qualified column check (definite error when table alias maps to a known non-CTE table)
    for col in tree.find_all(exp.Column):
        if col.table and col.name:
            t_key = col.table.lower()
            c_key = col.name.lower()
            if t_key in alias_map and t_key not in cte_names:
                real_tbl = alias_map[t_key]
                if c_key not in tbl_cols_lower[real_tbl]:
                    errors.append(f"Column '{col.table}.{col.name}' does not exist in table '{real_tbl}'.")

    # 2. Ambiguous unqualified column check when joining 2+ known tables
    unique_refs = list(dict.fromkeys(referenced_real_tables))
    if len(unique_refs) >= 2:
        for col in tree.find_all(exp.Column):
            if not col.table and col.name:
                c_key = col.name.lower()
                owners = [t for t in unique_refs if c_key in tbl_cols_lower[t]]
                if len(owners) >= 2 and not any(
                    isinstance(p, exp.Order) or isinstance(p, exp.Alias) for p in col.iter_ancestors()
                ):
                    warnings.append(f"Unqualified column '{col.name}' appears in multiple tables ({', '.join(owners)}); qualify with an alias.")
                    break

    # 3. Missing join condition & explicit CROSS JOIN warning
    for j in tree.find_all(exp.Join):
        kind = (j.kind or "").upper()
        if "CROSS" in kind:
            warnings.append("CROSS JOIN detected — verify this Cartesian product is intentional.")
        elif kind != "NATURAL" and j.args.get("on") is None and j.args.get("using") is None and not j.args.get("method"):
            warnings.append("JOIN without explicit ON/USING condition detected (potential Cartesian product).")

    # 4. Potential 1:N / M:N join fanout when summing/averaging across joins
    has_agg = any(isinstance(n, (exp.Sum, exp.Avg)) for n in tree.walk())
    has_join = any(isinstance(n, exp.Join) for n in tree.walk())
    if has_agg and has_join:
        rel_lookup = {}
        for r in relationships:
            rel_lookup[(r["from_table"].lower(), r["to_table"].lower())] = r.get("cardinality", "unknown")
            rel_lookup[(r["to_table"].lower(), r["from_table"].lower())] = (
                {"1:N": "N:1", "N:1": "1:N"}.get(r.get("cardinality", "unknown"), r.get("cardinality", "unknown"))
            )
        for i in range(len(unique_refs)):
            for j in range(i + 1, len(unique_refs)):
                card = rel_lookup.get((unique_refs[i], unique_refs[j]))
                if card in ("1:N", "N:1", "M:N"):
                    warnings.append(
                        f"Join between '{unique_refs[i]}' and '{unique_refs[j]}' has {card} cardinality; "
                        "verify SUM/AVG aggregation grain to prevent double counting."
                    )
                    break

    # 5. Suspicious DISTINCT combined with JOIN + SUM/COUNT
    if has_join and any(isinstance(n, (exp.Sum, exp.Count, exp.Avg)) for n in tree.walk()):
        for sel in tree.find_all(exp.Select):
            if sel.args.get("distinct"):
                warnings.append("DISTINCT combined with JOIN and aggregation — ensure it is not masking join duplication.")
                break

    # 6. Unsafe division without NULLIF / CASE guard
    for div in tree.find_all(exp.Div):
        denom = div.expression
        if isinstance(denom, exp.Literal) and denom.is_number:
            try:
                if float(denom.this) == 0:
                    errors.append("Division by literal zero detected.")
            except ValueError:
                pass
            continue
        if not any(isinstance(n, (exp.Nullif, exp.If, exp.Case)) for n in denom.walk()):
            warnings.append("Division without NULLIF(..., 0) guard may fail or return infinity on zero denominators.")
            break

    # 7. Unbounded WITH RECURSIVE CTE warning
    with_clause = tree.args.get("with_") or tree.args.get("with")
    if with_clause and with_clause.args.get("recursive"):
        has_bound = any(isinstance(n, (exp.Where, exp.Limit)) for n in with_clause.walk())
        if not has_bound:
            warnings.append("Recursive CTE has no visible WHERE/LIMIT termination condition.")

    # 8. SELECT * and missing LIMIT heuristic
    for sel in tree.find_all(exp.Select):
        if sel.parent is None:  # outermost SELECT
            if any(isinstance(e, exp.Star) for e in sel.expressions):
                if sum(len(tbl_cols_lower.get(t, ())) for t in unique_refs) > 8:
                    warnings.append("SELECT * on wide table(s) — select only needed columns for faster queries.")
            if not has_agg and sel.args.get("group") is None and sel.args.get("limit") is None and tree.args.get("limit") is None:
                warnings.append(f"No LIMIT specified; display is capped at {MAX_ROWS:,} rows.")

    # 9. Suspicious literal year comparison on DATE/TIMESTAMP column
    for eq in tree.find_all(exp.EQ):
        left, right = eq.left, eq.right
        if isinstance(left, exp.Column) and isinstance(right, exp.Literal) and re.fullmatch(r"\d{4}", str(right.this)):
            t_key = alias_map.get(left.table.lower(), unique_refs[0] if len(unique_refs) == 1 else "")
            col_type = tbl_types_lower.get(t_key, {}).get(left.name.lower(), "")
            if "DATE" in col_type or "TIME" in col_type:
                warnings.append(f"Comparing date/time column '{left.name}' directly to year '{right.this}' — verify date range or EXTRACT(YEAR ...).")

    return errors, warnings


def explain_sql_plan(con, sql: str, dialect: str = "duckdb") -> str:
    """Safely run non-executing EXPLAIN (never EXPLAIN ANALYZE) to inspect query cost."""
    dialect = dialect.lower()
    if dialect == "mssql":
        return ""  # MSSQL uses SET SHOWPLAN_TEXT (session mutation) — skip safely
    prefix = "EXPLAIN QUERY PLAN " if dialect == "sqlite" else "EXPLAIN "
    try:
        if dialect in ("duckdb", "sqlite"):
            cur = con.execute(f"{prefix}{sql}")
            rows = cur.fetchmany(20)
            return "\n".join(" | ".join(str(x) for x in r) for r in rows)[:1200]
        from sqlalchemy import text

        with con.connect() as conn:
            if dialect == "postgresql":
                conn.execute(text("SET LOCAL statement_timeout = 3000"))
            elif dialect == "mysql":
                conn.execute(text("SET SESSION TRANSACTION READ ONLY"))
            res = conn.execute(text(f"{prefix}{sql}"))
            rows = res.fetchmany(20)
            return "\n".join(" | ".join(str(x) for x in r) for r in rows)[:1200]
    except Exception:
        return ""


def verify_query_results(df: pd.DataFrame | None, truncated: bool = False) -> dict:
    """Deterministic post-execution verification flags for grounded explanations."""
    if df is None:
        return {"empty": True, "null_columns": [], "duplicate_rows": 0, "invalid_numeric": [], "truncated": False, "notes": []}
    notes: list[str] = []
    if df.empty:
        return {"empty": True, "null_columns": [], "duplicate_rows": 0, "invalid_numeric": [], "truncated": False, "notes": ["Query returned 0 matching rows."]}

    null_cols = [str(c) for c in df.columns if df[c].isna().any()]
    if null_cols:
        notes.append(f"Contains NULL values in: {', '.join(null_cols[:5])}.")
    dup_count = int(df.duplicated().sum()) if len(df) > 1 else 0
    if dup_count > 0:
        notes.append(f"Contains {dup_count:,} duplicate row(s).")
    invalid_num = []
    for c in df.columns:
        if pd.api.types.is_numeric_dtype(df[c]) and not pd.api.types.is_bool_dtype(df[c]):
            vals = pd.to_numeric(df[c], errors="coerce")
            if vals.isin([float("inf"), float("-inf")]).any():
                invalid_num.append(str(c))
    if invalid_num:
        notes.append(f"Infinite values detected in: {', '.join(invalid_num[:4])}.")
    if truncated:
        notes.append(f"Display truncated at {MAX_ROWS:,} rows (more rows exist).")
    return {
        "empty": False,
        "null_columns": null_cols,
        "duplicate_rows": dup_count,
        "invalid_numeric": invalid_num,
        "truncated": truncated,
        "notes": notes,
    }


def execute_sql(
    con,
    sql: str,
    timeout_seconds: int = QUERY_TIMEOUT_SECONDS,
    max_rows: int = MAX_ROWS,
    dialect: str = "duckdb",
) -> tuple[pd.DataFrame, bool, float]:
    """Execute a validated read-only SQL query with timeout, row cap, and timing."""
    dialect = dialect.lower()
    t0 = time.perf_counter()

    if dialect == "duckdb":
        timed_out = threading.Event()

        def _interrupt() -> None:
            timed_out.set()
            con.interrupt()

        timer = threading.Timer(timeout_seconds, _interrupt)
        timer.start()
        try:
            cursor = con.execute(sql)
            columns = [desc[0] for desc in (cursor.description or [])]
            rows = cursor.fetchmany(max_rows + 1)
        except duckdb.InterruptException as exc:
            if timed_out.is_set():
                raise TimeoutError(f"Query timed out after {timeout_seconds} seconds.") from exc
            raise
        finally:
            timer.cancel()

        if timed_out.is_set():
            raise TimeoutError(f"Query timed out after {timeout_seconds} seconds.")
    elif dialect == "sqlite":
        timed_out = threading.Event()

        def _interrupt_sqlite() -> None:
            timed_out.set()
            con.interrupt()

        timer = threading.Timer(timeout_seconds, _interrupt_sqlite)
        timer.start()
        try:
            cur = con.execute(sql)
            columns = [desc[0] for desc in (cur.description or [])]
            rows = cur.fetchmany(max_rows + 1)
        except Exception as exc:
            if timed_out.is_set():
                raise TimeoutError(f"Query timed out after {timeout_seconds} seconds.") from exc
            raise
        finally:
            timer.cancel()
    else:
        from sqlalchemy import text

        with con.connect() as conn:
            if dialect == "postgresql":
                conn.execute(text(f"SET LOCAL statement_timeout = {int(timeout_seconds * 1000)}"))
            elif dialect == "mysql":
                conn.execute(text("SET SESSION TRANSACTION READ ONLY"))
            result = conn.execute(text(sql))
            columns = list(result.keys())
            rows = result.fetchmany(max_rows + 1)

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)
    truncated = len(rows) > max_rows
    if truncated:
        rows = rows[:max_rows]
    df = pd.DataFrame(rows, columns=columns)
    if estimate_df_bytes(df) > MAX_RESULT_BYTES:
        raise MemoryError("Query result exceeded the 16 MB safety limit; select fewer columns or aggregate.")
    return df, truncated, elapsed_ms


def fetch_table_preview(source_con, table_name: str, dialect: str = "duckdb", limit: int = 50) -> pd.DataFrame:
    if dialect == "mssql":
        quoted = "[" + table_name.replace("]", "]]") + "]"
        sql = f"SELECT TOP {int(limit)} * FROM {quoted}"
    else:
        quote_char = "`" if dialect == "mysql" else '"'
        quoted = quote_char + table_name.replace(quote_char, quote_char * 2) + quote_char
        sql = f"SELECT * FROM {quoted} LIMIT {int(limit)}"
    df, _, _ = execute_sql(source_con, sql, timeout_seconds=10, max_rows=limit, dialect=dialect)
    return df


def df_to_csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8")


def df_to_excel_bytes(df: pd.DataFrame, sheet_name: str = "Results") -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name=sheet_name[:31], index=False)
    return buf.getvalue()


def fig_to_html_bytes(fig) -> bytes:
    return fig.to_html(full_html=True, include_plotlyjs="cdn").encode("utf-8")
