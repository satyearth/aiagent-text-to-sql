import html
from datetime import datetime
from pathlib import Path
import pandas as pd
import streamlit as st
from ai_agent import MODES, execute_generated_sql, run_sql_agent
from providers import (
    PROVIDER_IDS,
    PROVIDERS,
    format_provider_error,
    friendly_model_name,
    get_active_provider_id,
    get_provider_api_key,
    get_provider_base_url,
    get_provider_saved_model,
    get_provider_spec,
    has_saved_env_value,
    key_fingerprint,
    list_models,
    redact_secrets,
    remove_env_value,
    save_active_selection,
    save_env_value,
    test_connection,
)
from sql_engine import (
    LOCAL_CACHE_TTL_SECONDS,
    MAX_ROWS,
    QUERY_CACHE,
    SCHEMA_CACHE,
    build_duckdb_connection,
    close_source,
    connect_external_db,
    df_to_csv_bytes,
    df_to_excel_bytes,
    fetch_table_preview,
    fig_to_html_bytes,
    get_schema_info,
    load_uploaded_files,
    validate_glossary_expression,
)
from storage import (
    DEFAULT_QUERY_SETTINGS,
    date_group_label,
    hydrate_message,
    load_local_state,
    make_conversation,
    save_local_state,
)
from visualization import build_chart, compatible_chart_types

st.set_page_config(
    page_title="Text-to-SQL Agent",
    page_icon=":material/database:",
    layout="wide",
    initial_sidebar_state="auto",
)

CSS_PATH = Path(__file__).resolve().parent / "style.css"

LOGO_SVG = """
<div class="brand-row">
  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
    <ellipse cx="12" cy="6" rx="7" ry="2.8" stroke="currentColor" stroke-width="1.8"/>
    <path d="M5 6v6c0 1.55 3.13 2.8 7 2.8s7-1.25 7-2.8V6" stroke="currentColor" stroke-width="1.8"/>
    <path d="M5 12v6c0 1.55 3.13 2.8 7 2.8s7-1.25 7-2.8v-6" stroke="currentColor" stroke-width="1.8"/>
  </svg>
  <span class="brand-name">Text-to-SQL Agent</span>
</div>
"""

QUICK_SUGGESTIONS = [
    ("Explore tables", ":material/table_chart:", "Show the tables, row counts, and sample structure available in the connected data."),
    ("Summarize metrics", ":material/bar_chart:", "Summarize the key totals, counts, and breakdowns in the active dataset using SQL."),
    ("Find insights", ":material/lightbulb:", "Give me 5 actionable insights from this dataset using SQL queries."),
]


# --- Persistence Wrapper ---
def _persist() -> None:
    save_local_state(
        st.session_state.theme,
        st.session_state.privacy,
        st.session_state.conversations,
        st.session_state.active_conv_id,
        glossaries=st.session_state.glossaries,
        query_settings=st.session_state.query_settings,
    )


def _source_scope_id() -> str:
    db = st.session_state.db_source
    if db and db.get("kind") == "db":
        return db.get("source_id", f"{db.get('dialect', 'db')}:{db.get('label', 'db')}")
    if st.session_state.tables:
        return "local:" + ",".join(sorted(st.session_state.tables.keys()))
    return "default"


def _bump_data_version() -> None:
    old_id = st.session_state.get("last_source_id", "")
    new_id = _source_scope_id()
    for sid in {old_id, new_id}:
        if sid:
            QUERY_CACHE.invalidate_prefix(f"{sid}:")
            SCHEMA_CACHE.invalidate_prefix(f"{sid}:")
    st.session_state.data_version = f"v{int(st.session_state.get('data_version', 'v0').lstrip('v')) + 1}"
    st.session_state.last_source_id = new_id


def _create_new_chat() -> None:
    conv = make_conversation("New chat")
    st.session_state.conversations[conv["id"]] = conv
    st.session_state.active_conv_id = conv["id"]
    st.session_state.pending_request = None
    _persist()


# --- Cached Model Discovery (keeps reruns instant) ---
@st.cache_data(ttl=300, show_spinner=False)
def _cached_list_models(provider_id: str, key_hash: str, api_key: str, base_url: str) -> tuple[list[str], str]:
    try:
        models = list_models(provider_id, api_key, base_url)
        err = "" if models else "No chat models returned. Enter a model ID manually."
        return models, err
    except Exception as exc:
        return [], format_provider_error(exc, provider_id, api_key)


def _refresh_provider_models(provider_id: str, api_key: str, base_url: str, force: bool = False) -> None:
    if force:
        _cached_list_models.clear()
    kh = key_fingerprint(f"{api_key}|{base_url}")
    models, err = _cached_list_models(provider_id, kh, api_key, base_url)
    st.session_state.provider_models[provider_id] = models
    st.session_state.provider_model_err[provider_id] = err
    st.session_state.provider_model_hash[provider_id] = kh


# --- Session State Bootstrap ---
if "initialized" not in st.session_state:
    persisted = load_local_state()
    st.session_state.theme = persisted.get("theme", "dark") if persisted.get("theme") in ("dark", "light") else "dark"
    st.session_state.privacy = {
        "share_schema": True,
        "share_samples": False,
        "share_results": False,
        **persisted.get("privacy", {}),
    }
    st.session_state.query_settings = {
        **DEFAULT_QUERY_SETTINGS,
        **persisted.get("query_settings", {}),
    }
    st.session_state.glossaries = persisted.get("glossaries", {}) if isinstance(persisted.get("glossaries"), dict) else {}
    st.session_state.data_version = "v1"
    st.session_state.last_source_id = "default"
    convs: dict[str, dict] = {}
    for c in persisted.get("conversations", []):
        cid = c.get("id")
        if cid:
            convs[cid] = {
                "id": cid,
                "title": c.get("title", "New chat"),
                "updated_at": c.get("updated_at", datetime.now().isoformat()),
                "dataset_names": c.get("dataset_names", []),
                "source_id": c.get("source_id", ""),
                "structured_context": c.get("structured_context", {}) if isinstance(c.get("structured_context"), dict) else {},
                "messages": [hydrate_message(m) for m in c.get("messages", [])],
            }
    st.session_state.conversations = convs
    active_cid = persisted.get("active_conv_id")
    if active_cid and active_cid in convs:
        st.session_state.active_conv_id = active_cid
    elif convs:
        st.session_state.active_conv_id = next(iter(convs.keys()))
    else:
        st.session_state.active_conv_id = None
        _create_new_chat()

    st.session_state.tables = {}
    st.session_state.db_source = None
    st.session_state.duckdb_con = None
    st.session_state.active_table = ""
    st.session_state.sql_mode = "Auto"

    pid = get_active_provider_id()
    st.session_state.provider_id = pid
    st.session_state.provider_models = {}
    st.session_state.provider_model_hash = {}
    st.session_state.provider_model_err = {}
    st.session_state.active_model = get_provider_saved_model(pid)
    st.session_state.clear_key_widget = False
    st.session_state.pending_prompt = None
    st.session_state.pending_request = None
    st.session_state.composer_notice = ""
    st.session_state.scroll_to_bottom = False
    st.session_state.initialized = True


def _apply_theme_css() -> None:
    css = CSS_PATH.read_text(encoding="utf-8") if CSS_PATH.exists() else ""
    if st.session_state.theme == "light":
        vars_css = (
            ":root {"
            "--bg-main:#F7F6F2; --bg-sidebar:#EFEEE9; --bg-composer:#FFFFFF; "
            "--bg-popover:#FFFFFF; --bg-surface:#FFFFFF; --bg-elevated:#F2F1ED; "
            "--bg-hover:#E7E5DE; --bg-user-bubble:#E7E5DE; --bg-pill-active:#E7E5DE; "
            "--border-subtle:#E1DFD9; --border-strong:#CECCC5; "
            "--text-primary:#171714; --text-secondary:#6B6961; --text-muted:#66645C; "
            "--send-bg:#171714; --send-fg:#FFFFFF; "
            "--accent-blue:#3569A8; --accent-orange:#F4510B; --accent-teal:#16877C; "
            "--status-success:#16877C; --status-warning:#B45309; --status-error:#B91C1C; "
            "--error-bg:#FDF3F2; --error-border:#EBC2BE; "
            "--warn-bg:#FEF9F0; --warn-border:#ECD3A7; "
            "--code-kw:#1D4ED8; --code-str:#0F766E; --code-num:#B45309; "
            "--composer-shadow:0 2px 10px rgba(23,23,20,0.05); }"
        )
    else:
        vars_css = (
            ":root {"
            "--bg-main:#121210; --bg-sidebar:#191815; --bg-composer:#24231F; "
            "--bg-popover:#24231F; --bg-surface:#24231F; --bg-elevated:#2D2C27; "
            "--bg-hover:#31302B; --bg-user-bubble:#31302B; --bg-pill-active:#31302B; "
            "--border-subtle:#35342F; --border-strong:#47453E; "
            "--text-primary:#F7F7F5; --text-secondary:#AAA79E; --text-muted:#8E8B82; "
            "--send-bg:#F7F7F5; --send-fg:#171714; "
            "--accent-blue:#3569A8; --accent-orange:#F4510B; --accent-teal:#16877C; "
            "--status-success:#2BB673; --status-warning:#D97706; --status-error:#E5484D; "
            "--error-bg:#231817; --error-border:#4E2D2A; "
            "--warn-bg:#231E15; --warn-border:#4D3D21; "
            "--code-kw:#79B8FF; --code-str:#7EE787; --code-num:#FFA657; "
            "--composer-shadow:0 2px 12px rgba(0,0,0,0.30); }"
        )
    st.markdown(
        f"<style>@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&display=swap');\n{vars_css}\n{css}</style>",
        unsafe_allow_html=True,
    )


def _rebuild_duckdb() -> None:
    if st.session_state.duckdb_con is not None:
        try:
            st.session_state.duckdb_con.close()
        except Exception:
            pass
    if st.session_state.tables:
        st.session_state.duckdb_con = build_duckdb_connection(st.session_state.tables)
        if st.session_state.active_table not in st.session_state.tables:
            st.session_state.active_table = next(iter(st.session_state.tables.keys()))
    else:
        st.session_state.duckdb_con = None


def _current_data_context() -> tuple[object, str, set[str], dict, list[dict], dict[str, int]]:
    db = st.session_state.db_source
    if db and db.get("kind") == "db":
        sid = db.get("source_id", f"{db['dialect']}:{db['label']}")
        ck = f"{sid}:{st.session_state.data_version}:schema"
        _, meta, rels = get_schema_info(None, {}, include_samples=False, db_source=db, cache_key=ck)
        allowed = set(db["tables"])
        if st.session_state.active_table not in allowed and db["tables"]:
            st.session_state.active_table = db["tables"][0]
        return db["conn"], db["dialect"], allowed, meta, rels, db.get("row_counts", {})

    tables = st.session_state.tables
    if tables:
        if st.session_state.duckdb_con is None:
            _rebuild_duckdb()
        sid = _source_scope_id()
        ck = f"{sid}:{st.session_state.data_version}:schema"
        _, meta, rels = get_schema_info(
            st.session_state.duckdb_con,
            tables,
            include_samples=st.session_state.privacy["share_samples"],
            cache_key=ck,
        )
        counts = {t: len(df) for t, df in tables.items()}
        return st.session_state.duckdb_con, "duckdb", set(tables.keys()), meta, rels, counts

    return None, "duckdb", set(), {}, [], {}


def _attach_files(files, replace: bool = False) -> tuple[int, str]:
    if not files:
        return 0, ""
    try:
        existing = set() if replace else set(st.session_state.tables.keys())
        loaded = load_uploaded_files(files, existing_names=existing)
        if st.session_state.db_source:
            close_source(st.session_state.db_source)
            st.session_state.db_source = None
        if replace:
            st.session_state.tables = loaded
        else:
            st.session_state.tables.update(loaded)
        _rebuild_duckdb()
        _bump_data_version()
        if loaded and (replace or not st.session_state.active_table):
            st.session_state.active_table = next(iter(loaded.keys()))
        return len(loaded), ""
    except Exception as exc:
        return 0, str(exc)


# --- Dialogs: Data Sources & Settings ---
SETTINGS_SECTIONS = ["AI providers", "Data sources", "Glossary", "Privacy", "Appearance", "Advanced"]


@st.dialog("Data sources", width="medium")
def _data_sources_dialog() -> None:
    with st.container(key="ds_modal"):
        t_files, t_db = st.tabs(["Upload files", "Connect database"])
        with t_files:
            uploaded = st.file_uploader(
                "Upload dataset files",
                type=["csv", "tsv", "xlsx", "xls", "parquet", "json"],
                accept_multiple_files=True,
                key="dlg_upload",
            )
            replace_mode = st.checkbox("Replace existing uploaded datasets", value=False)
            if st.button("Load files", type="primary", width="stretch", disabled=not uploaded):
                count, err = _attach_files(uploaded, replace=replace_mode)
                if err:
                    st.error(err)
                else:
                    st.success(f"Loaded {count} table(s).")
                    st.rerun()

        with t_db:
            db_type = st.selectbox("Database", ["sqlite", "duckdb", "postgresql", "mysql", "mssql"])
            cfg: dict = {}
            if db_type in ("sqlite", "duckdb"):
                cfg["path"] = st.text_input("Local file path (read-only)", placeholder="C:/data/sales.db")
            else:
                c1, c2 = st.columns([3, 1])
                with c1:
                    cfg["host"] = st.text_input("Host", value="localhost")
                with c2:
                    cfg["port"] = st.text_input("Port", value={"postgresql": "5432", "mysql": "3306", "mssql": "1433"}[db_type])
                cfg["database"] = st.text_input("Database name")
                cfg["username"] = st.text_input("Read-only username")
                cfg["password"] = st.text_input("Password", type="password")
                if db_type == "mssql":
                    cfg["odbc_driver"] = st.text_input("ODBC driver", value="ODBC Driver 17 for SQL Server")
            st.caption("Databases open in read-only mode. Passwords are never saved to disk.")
            if st.button("Test & connect", type="primary", width="stretch"):
                try:
                    src = connect_external_db(db_type, cfg)
                    if st.session_state.db_source:
                        close_source(st.session_state.db_source)
                    st.session_state.db_source = src
                    st.session_state.tables = {}
                    _rebuild_duckdb()
                    _bump_data_version()
                    st.session_state.active_table = src["tables"][0] if src["tables"] else ""
                    st.success(f"Connected to {src['label']} ({len(src['tables'])} table(s)).")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Connection failed: {redact_secrets(str(exc), cfg.get('password', ''))}")


@st.dialog("Settings", width="large")
def _settings_dialog() -> None:
    with st.container(key="settings_modal"):
        nav_col, body_col = st.columns([1.05, 2.95], gap="medium")
        with nav_col:
            section = st.radio(
                "Settings sections",
                SETTINGS_SECTIONS,
                key="settings_nav_section",
                label_visibility="collapsed",
            )
        with body_col:
            if section == "AI providers":
                pid = st.selectbox(
                    "Provider",
                    PROVIDER_IDS,
                    index=PROVIDER_IDS.index(st.session_state.provider_id),
                    format_func=lambda k: PROVIDERS[k]["name"],
                    key="set_provider",
                )
                if pid != st.session_state.provider_id:
                    st.session_state.provider_id = pid
                    st.session_state.active_model = get_provider_saved_model(pid)
                    save_active_selection(pid, st.session_state.active_model)
                    st.rerun()

                spec = get_provider_spec(pid)
                key_state = f"key_in_{pid}"
                if st.session_state.pop("clear_key_widget", False):
                    st.session_state[key_state] = ""
                if key_state not in st.session_state:
                    st.session_state[key_state] = get_provider_api_key(pid)

                api_key = st.text_input(
                    f"{spec['name']} API key" + (" (optional)" if not spec["requires_key"] else ""),
                    type="password",
                    key=key_state,
                    placeholder="Optional for local endpoints" if not spec["requires_key"] else "Enter API key",
                    help=f"Stored locally in .env under {spec['key_env']}. Never shared with other providers.",
                )
                saved_exists = has_saved_env_value(spec["key_env"])
                c1, c2 = st.columns(2, gap="small")
                with c1:
                    if st.button("Save key", type="primary", key="btn_save_key", width="stretch"):
                        if api_key.strip():
                            save_env_value(spec["key_env"], api_key)
                            st.success("Saved locally in .env.")
                        else:
                            st.warning("Enter a key first.")
                with c2:
                    if st.button("Remove key", key="btn_remove_key", width="stretch", disabled=not saved_exists):
                        remove_env_value(spec["key_env"])
                        st.session_state.clear_key_widget = True
                        st.session_state.provider_models[pid] = []
                        st.session_state.provider_model_hash[pid] = ""
                        st.rerun()

                with st.expander("Endpoint & model options"):
                    base_url = st.text_input(
                        "Base URL",
                        value=get_provider_base_url(pid),
                        placeholder=spec["base_url"] or "https://your-endpoint/v1",
                        key=f"url_in_{pid}",
                    ).strip()
                    if base_url != get_provider_base_url(pid):
                        save_env_value(spec["url_env"], base_url) if base_url else remove_env_value(spec["url_env"])
                    manual_model = st.text_input(
                        "Manual model ID",
                        value=st.session_state.active_model,
                        placeholder="org/model-id",
                        key=f"man_mod_{pid}",
                    ).strip()
                    if manual_model and manual_model != st.session_state.active_model:
                        st.session_state.active_model = manual_model
                        save_active_selection(pid, manual_model)

                base_url = get_provider_base_url(pid)
                c3, c4 = st.columns(2, gap="small")
                with c3:
                    if st.button("Refresh models", width="stretch"):
                        with st.spinner("Fetching models..."):
                            _refresh_provider_models(pid, api_key, base_url, force=True)
                with c4:
                    if st.button("Test connection", width="stretch"):
                        with st.spinner("Testing..."):
                            ok, msg = test_connection(pid, api_key, base_url, st.session_state.active_model)
                        st.success(msg) if ok else st.error(msg)

                err = st.session_state.provider_model_err.get(pid, "")
                if err:
                    st.warning(err)

            elif section == "Data sources":
                if st.session_state.db_source:
                    st.write(f"Connected database: **{st.session_state.db_source['label']}** ({st.session_state.db_source['dialect'].upper()}, read-only)")
                    st.caption(f"{len(st.session_state.db_source['tables'])} table(s) discovered.")
                elif st.session_state.tables:
                    st.write(f"**{len(st.session_state.tables)}** uploaded table(s) loaded in DuckDB:")
                    for t, df in st.session_state.tables.items():
                        st.caption(f"• {t} — {len(df):,} rows × {len(df.columns)} cols")
                else:
                    st.caption("No datasets or databases connected.")
                if st.button("Manage data sources", width="stretch"):
                    st.session_state.open_data_sources_dlg = True
                    st.rerun()

            elif section == "Glossary":
                scope = _source_scope_id()
                st.caption(f"Scoped to: {scope}")
                entries = list(st.session_state.glossaries.get(scope, []))
                if entries:
                    for gi, g_item in enumerate(entries):
                        c_txt, c_del = st.columns([3.3, 1.4], vertical_alignment="center")
                        with c_txt:
                            line = f"**{g_item['term']}**" + (f" = `{g_item['expression']}`" if g_item.get("expression") else "")
                            st.markdown(line)
                            if g_item.get("description"):
                                st.caption(g_item["description"])
                        with c_del:
                            if st.button("Remove", key=f"del_g_{gi}", width="stretch"):
                                entries.pop(gi)
                                st.session_state.glossaries[scope] = entries
                                _persist()
                                st.rerun()
                else:
                    st.caption("No business glossary terms defined for this data source yet.")

                g_term = st.text_input("Term", placeholder="e.g. Net Revenue", key="g_term_in")
                g_expr = st.text_input("SQL expression (optional)", placeholder="e.g. SUM(net_amount)", key="g_expr_in")
                g_date = st.text_input("Preferred date column (optional)", placeholder="e.g. order_date", key="g_date_in")
                g_desc = st.text_input("Description (optional)", placeholder="Business definition", key="g_desc_in")
                if st.button("Add glossary term", width="stretch"):
                    if not g_term.strip():
                        st.warning("Enter a term name.")
                    else:
                        dialect_now = st.session_state.db_source["dialect"] if st.session_state.db_source else "duckdb"
                        valid_expr = True
                        if g_expr.strip():
                            ok, msg_or_expr = validate_glossary_expression(g_expr, dialect=dialect_now)
                            if not ok:
                                st.error(msg_or_expr)
                                valid_expr = False
                            clean_expr = msg_or_expr
                        else:
                            clean_expr = ""
                        if valid_expr:
                            entries.append(
                                {
                                    "term": g_term.strip(),
                                    "expression": clean_expr,
                                    "preferred_date_col": g_date.strip(),
                                    "description": g_desc.strip(),
                                }
                            )
                            st.session_state.glossaries[scope] = entries
                            _persist()
                            st.success(f"Added '{g_term.strip()}'.")
                            st.rerun()

            elif section == "Privacy":
                st.caption(
                    "When schema sharing is enabled, external AI providers receive your question and relevant schema metadata. "
                    "Raw sample values and query result rows stay local unless explicitly enabled below."
                )
                s_schema = st.checkbox("Share schema metadata (tables, columns, types, keys)", value=st.session_state.privacy["share_schema"])
                s_samples = st.checkbox("Share up to 3 sample values per column", value=st.session_state.privacy["share_samples"])
                s_results = st.checkbox(
                    "Share query result rows with AI for explanations",
                    value=st.session_state.privacy["share_results"],
                    help="When off, deterministic local summaries are used instead of sending rows to AI providers.",
                )
                if (
                    s_schema != st.session_state.privacy["share_schema"]
                    or s_samples != st.session_state.privacy["share_samples"]
                    or s_results != st.session_state.privacy["share_results"]
                ):
                    st.session_state.privacy = {
                        "share_schema": s_schema,
                        "share_samples": s_samples,
                        "share_results": s_results,
                    }
                    _persist()
                if st.button("Clear all conversation history", width="stretch"):
                    st.session_state.conversations = {}
                    _create_new_chat()
                    st.rerun()

            elif section == "Appearance":
                theme_pick = st.radio(
                    "Theme",
                    ["dark", "light"],
                    index=0 if st.session_state.theme == "dark" else 1,
                    format_func=lambda t: "Dark (#121210)" if t == "dark" else "Light (#F7F6F2)",
                    horizontal=True,
                )
                if theme_pick != st.session_state.theme:
                    st.session_state.theme = theme_pick
                    st.session_state.reopen_settings_dlg = True
                    _persist()
                    st.rerun()

            elif section == "Advanced":
                qs = dict(st.session_state.query_settings)
                en_cache = st.checkbox("Enable bounded local query cache (DuckDB/SQLite)", value=bool(qs.get("enable_cache", True)))
                rem_ttl = st.number_input(
                    "Remote DB cache TTL (seconds; 0 = disabled)",
                    min_value=0,
                    max_value=300,
                    value=int(qs.get("remote_cache_ttl", 0)),
                    step=15,
                )
                max_tbls = st.number_input(
                    "Max linked schema tables per query",
                    min_value=3,
                    max_value=30,
                    value=int(qs.get("max_schema_tables", 8)),
                    step=1,
                )
                run_exp = st.checkbox(
                    "Inspect non-executing EXPLAIN plan on complex queries",
                    value=bool(qs.get("run_explain", True)),
                )
                if (
                    en_cache != qs.get("enable_cache")
                    or int(rem_ttl) != qs.get("remote_cache_ttl")
                    or int(max_tbls) != qs.get("max_schema_tables")
                    or run_exp != qs.get("run_explain")
                ):
                    st.session_state.query_settings = {
                        "enable_cache": en_cache,
                        "remote_cache_ttl": int(rem_ttl),
                        "max_schema_tables": int(max_tbls),
                        "run_explain": run_exp,
                    }
                    _persist()

                cstats = QUERY_CACHE.stats()
                st.caption(
                    f"Query cache: {cstats['entries']} entries · {cstats['bytes'] // 1024} KB · "
                    f"{cstats['hits']} hit(s) / {cstats['misses']} miss(es)"
                )
                if st.button("Clear local caches", width="stretch"):
                    QUERY_CACHE.clear()
                    SCHEMA_CACHE.clear()
                    _cached_list_models.clear()
                    st.success("Cleared query, schema, and model caches.")


def _render_table(df: pd.DataFrame, max_rows: int = 200) -> None:
    """Render a compact, AnalysisLab-styled theme-aware HTML table with safe escaping and tabular numerals."""
    if df is None or df.empty:
        return
    view = df.head(max_rows)
    num_cols = {
        c for c in view.columns
        if not pd.api.types.is_bool_dtype(view[c]) and pd.api.types.is_numeric_dtype(view[c])
    }
    headers = "".join(
        f'<th class="{"num" if c in num_cols else ""}">{html.escape(str(c))}</th>'
        for c in view.columns
    )
    rows_html = []
    for _, row in view.iterrows():
        cells = []
        for c in view.columns:
            val = row[c]
            cls = "num" if c in num_cols else ""
            if pd.isna(val):
                txt = '<span class="null-cell">—</span>'
            elif c in num_cols:
                if isinstance(val, float) and not val.is_integer():
                    txt = html.escape(f"{val:,.2f}")
                elif isinstance(val, (int, float)) and not isinstance(val, bool):
                    txt = html.escape(f"{int(val):,}")
                else:
                    txt = html.escape(str(val))
            else:
                txt = html.escape(str(val))
            cells.append(f'<td class="{cls}">{txt}</td>')
        rows_html.append(f"<tr>{''.join(cells)}</tr>")
    more_note = (
        f'<div class="table-foot">Showing first {len(view):,} of {len(df):,} rows</div>'
        if len(df) > max_rows
        else ""
    )
    st.markdown(
        f'<div class="sql-table-wrap"><table class="sql-table"><thead><tr>{headers}</tr></thead>'
        f'<tbody>{"".join(rows_html)}</tbody></table></div>{more_note}',
        unsafe_allow_html=True,
    )


# --- Message Rendering ---
def _render_kpis(kpis: list[dict]) -> None:
    if not kpis:
        return
    cls = "kpi-row kpi-row--single" if len(kpis) == 1 else "kpi-row"
    cards = "".join(
        f'<div class="kpi-cell"><div class="kpi-label">{html.escape(str(k["label"]))}</div>'
        f'<div class="kpi-val">{html.escape(str(k["value"]))}</div></div>'
        for k in kpis[:5]
    )
    st.markdown(f'<div class="{cls}">{cards}</div>', unsafe_allow_html=True)


def _is_redundant_scalar_insight(insight: str, kpis: list[dict]) -> bool:
    """Return True when insight text merely repeats single-row KPI label/value without added explanation."""
    if not insight or not kpis:
        return False
    txt = insight.strip()
    if txt.lower().startswith("returned **1 row"):
        return True
    # Matches deterministic single-row summary like "**Total Rows**: 550" or "**A**: 1 · **B**: 2"
    parts = [p.strip() for p in txt.split("·") if p.strip()]
    if len(parts) == len(kpis) and all(p.startswith("**") and "**:" in p for p in parts):
        return True
    return False


def _render_actions(msg: dict, idx: int, cid: str, df, fig, con, allowed_tables: set[str], dialect: str, show_run_sql: bool) -> None:
    with st.container(horizontal=True, gap="small"):
        if show_run_sql and msg.get("sql") and not msg.get("executed", False) and con is not None:
            if st.button("Run SQL", icon=":material/play_arrow:", type="primary", key=f"run_sql_{cid}_{idx}"):
                run_res = execute_generated_sql(con, msg["sql"], allowed_tables, dialect=dialect)
                if run_res.get("success"):
                    msg.update(run_res)
                else:
                    msg["error"] = run_res.get("error", "Execution failed.")
                    msg["error_type"] = "sql"
                _persist()
                st.rerun()
        with st.popover("Copy", icon=":material/content_copy:"):
            st.code(msg.get("sql") or msg.get("insight") or "", language="sql" if msg.get("sql") else "markdown")
        with st.popover("Export", icon=":material/download:"):
            if isinstance(df, pd.DataFrame) and not df.empty:
                st.download_button("CSV", df_to_csv_bytes(df), f"results_{idx+1}.csv", "text/csv", key=f"csv_{cid}_{idx}", width="stretch")
                st.download_button("Excel", df_to_excel_bytes(df), f"results_{idx+1}.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key=f"xlsx_{cid}_{idx}", width="stretch")
            if msg.get("sql"):
                st.download_button("SQL", msg["sql"].encode("utf-8"), f"query_{idx+1}.sql", "text/sql", key=f"sql_{cid}_{idx}", width="stretch")
            if fig is not None:
                st.download_button("Chart (HTML)", fig_to_html_bytes(fig), f"chart_{idx+1}.html", "text/html", key=f"html_{cid}_{idx}", width="stretch")


def _render_details_expander(msg: dict) -> None:
    detail_notes = (
        msg.get("assumptions")
        or msg.get("warnings")
        or (msg.get("verification") or {}).get("notes")
        or msg.get("plan_notes")
        or msg.get("steps")
    )
    if detail_notes:
        with st.expander("Details & checks", expanded=False):
            for s in msg.get("steps", []):
                st.caption(f"• {s}")
            for a in msg.get("assumptions", []):
                st.caption(f"Assumption: {a}")
            for w in msg.get("warnings", []):
                st.caption(f"Warning: {w}")
            for vn in (msg.get("verification") or {}).get("notes", []):
                st.caption(f"Result check: {vn}")
            tu = msg.get("token_usage") or {}
            if msg.get("ai_calls") or tu.get("total_tokens"):
                st.caption(f"AI calls: {msg.get('ai_calls', 0)} · Tokens: {tu.get('total_tokens', 0):,}")
            if msg.get("plan_notes"):
                st.code(msg["plan_notes"], language="text")


def _render_assistant(msg: dict, idx: int, con, allowed_tables: set[str], dialect: str) -> None:
    cid = st.session_state.active_conv_id
    theme = st.session_state.theme

    if msg.get("error"):
        prefix = "SQL error: " if msg.get("error_type") == "sql" else ""
        st.error(f"{prefix}{msg['error']}")
        if msg.get("sql"):
            with st.expander("Last attempted SQL"):
                st.code(msg["sql"], language="sql")
        if msg.get("attempts"):
            with st.expander(f"Correction attempts ({len(msg['attempts'])})"):
                for att in msg["attempts"]:
                    st.caption(f"Attempt {att['attempt']}: {att['error']}")
                    if att.get("sql"):
                        st.code(att["sql"], language="sql")
        if msg.get("question"):
            if st.button("Retry", icon=":material/refresh:", key=f"retry_{cid}_{idx}"):
                conv = st.session_state.conversations.get(cid)
                if conv and 0 <= idx < len(conv["messages"]):
                    has_prev_user = idx > 0 and conv["messages"][idx - 1].get("role") == "user"
                    if has_prev_user:
                        # Remove failed assistant turn so retry replaces it without duplicating user message
                        conv["messages"].pop(idx)
                        st.session_state.pending_request = {
                            "conv_id": cid,
                            "question": msg["question"],
                            "mode": st.session_state.sql_mode,
                            "reuse_last_user": True,
                        }
                        st.session_state.scroll_to_bottom = True
                        _persist()
                        st.rerun()
                st.session_state.pending_prompt = msg["question"]
                st.rerun()
        return

    rendered = False
    df = msg.get("df")
    kpis = msg.get("kpis") or []
    insight_text = msg.get("insight") or ""
    has_scalar_kpi = bool(kpis) and isinstance(df, pd.DataFrame) and len(df) == 1 and len(df.columns) <= 5
    is_sql_only = bool(msg.get("sql")) and not msg.get("executed", False)

    if is_sql_only:
        # Generate SQL mode: concise note -> clean SQL block -> compact validation status -> actions -> collapsed details
        if insight_text:
            st.markdown(insight_text)
        st.code(msg["sql"], language="sql")
        warn_n = len(msg.get("warnings") or [])
        status_cls = "sql-status--warn" if warn_n else "sql-status--ok"
        status_txt = f"{warn_n} warning{'s' if warn_n != 1 else ''} · Review before running" if warn_n else "Validated read-only SQL"
        st.markdown(f'<div class="sql-status {status_cls}">{html.escape(status_txt)}</div>', unsafe_allow_html=True)
        _render_actions(msg, idx, cid, df, None, con, allowed_tables, dialect, show_run_sql=True)
        _render_details_expander(msg)
        return

    # Auto mode: KPI/insight -> chart/table -> compact execution metadata -> actions -> collapsed SQL & details
    if kpis:
        _render_kpis(kpis)
        rendered = True

    if insight_text and not (has_scalar_kpi and _is_redundant_scalar_insight(insight_text, kpis)):
        st.markdown(insight_text)
        rendered = True

    fig = None
    if isinstance(df, pd.DataFrame) and len(df) >= 2:
        compat = compatible_chart_types(df)
        if compat:
            ct_key = f"ctype_{cid}_{idx}"
            default_hint = msg.get("chart_hint") or "Auto"
            if default_hint not in compat:
                default_hint = "Auto"
            if len(compat) > 2:
                cur_pick = st.session_state.get(ct_key, default_hint)
                if cur_pick not in compat:
                    cur_pick = default_hint
                with st.container(horizontal=True, horizontal_alignment="right"):
                    with st.popover(cur_pick, icon=":material/bar_chart:"):
                        c_pick = st.radio(
                            "Chart type",
                            compat,
                            index=compat.index(cur_pick),
                            key=ct_key,
                            label_visibility="collapsed",
                        )
            else:
                c_pick = default_hint
            try:
                fig = build_chart(df, chart_type=c_pick, theme=theme)
            except Exception:
                fig = None
            if fig is not None:
                st.plotly_chart(fig, width="stretch", theme=None, key=f"plot_{cid}_{idx}")
                rendered = True

    queries = msg.get("queries")
    if queries:
        rendered = True
        with st.expander(f"SQL queries & results ({len(queries)})", expanded=False):
            for q_item in queries:
                st.markdown(f"**{q_item['title']}**")
                st.code(q_item["sql"], language="sql")
                qdf = q_item.get("df")
                if isinstance(qdf, pd.DataFrame) and not qdf.empty:
                    _render_table(qdf)
    elif isinstance(df, pd.DataFrame):
        if df.empty:
            st.info("Query returned 0 rows.")
        elif len(df) <= 20 and fig is None and not has_scalar_kpi:
            if msg.get("truncated"):
                st.caption(f"Showing first {MAX_ROWS:,} rows (results truncated).")
            _render_table(df)
        else:
            with st.expander("Result table", expanded=False):
                if msg.get("truncated"):
                    st.caption(f"Showing first {MAX_ROWS:,} rows (results truncated).")
                _render_table(df)
        rendered = True

    meta_parts = []
    if msg.get("executed") and msg.get("row_count") is not None:
        rc = msg["row_count"]
        meta_parts.append(f"{rc:,}{'+' if msg.get('truncated') else ''} row{'s' if rc != 1 else ''}")
    if msg.get("cached"):
        meta_parts.append("cached")
    elif msg.get("exec_ms") is not None:
        meta_parts.append(f"{msg['exec_ms']:.1f} ms")
    if msg.get("retries", 0) > 0:
        n = msg["retries"]
        meta_parts.append(f"Auto-corrected ({n} {'retry' if n == 1 else 'retries'})")
    if meta_parts:
        st.markdown(f'<div class="meta-caption">{" · ".join(meta_parts)}</div>', unsafe_allow_html=True)

    if rendered:
        _render_actions(msg, idx, cid, df, fig, con, allowed_tables, dialect, show_run_sql=False)
        if msg.get("sql") and not queries:
            with st.expander("SQL query", expanded=False):
                st.code(msg["sql"], language="sql")
        _render_details_expander(msg)
    else:
        st.warning("No response was generated. Try rephrasing your question or checking Settings.")


# --- Apply Theme & Load Data Context ---
_apply_theme_css()
if st.session_state.pop("open_data_sources_dlg", False):
    _data_sources_dialog()
elif st.session_state.pop("reopen_settings_dlg", False):
    _settings_dialog()
con, dialect, allowed_tables, schema_meta, relationships, row_counts = _current_data_context()

# Cached single-shot model discovery when provider key is configured (or local)
pid = st.session_state.provider_id
cur_key = get_provider_api_key(pid)
cur_url = get_provider_base_url(pid)
cur_hash = key_fingerprint(f"{cur_key}|{cur_url}")
if (cur_key or get_provider_spec(pid)["local"]) and st.session_state.provider_model_hash.get(pid) != cur_hash:
    _refresh_provider_models(pid, cur_key, cur_url)


# --- Sidebar (compact 260px, left-aligned rows, pinned bottom footer) ---
with st.sidebar:
    st.markdown(LOGO_SVG, unsafe_allow_html=True)

    if st.button("New chat", icon=":material/edit_square:", width="stretch"):
        _create_new_chat()
        st.rerun()

    search_q = st.text_input(
        "Search chats",
        placeholder="Search chats",
        label_visibility="collapsed",
    ).strip().lower()

    if st.button("Data sources", icon=":material/database:", width="stretch"):
        _data_sources_dialog()

    if schema_meta:
        st.markdown('<div class="nav-section-label">Connected</div>', unsafe_allow_html=True)
        table_list = list(schema_meta.keys())
        st.session_state.active_table = st.selectbox(
            "Active table",
            table_list,
            index=table_list.index(st.session_state.active_table) if st.session_state.active_table in table_list else 0,
            label_visibility="collapsed",
        )
        if st.session_state.db_source:
            st.caption(f"{st.session_state.db_source['label']} ({dialect.upper()}, read-only)")
            if st.button("Disconnect", icon=":material/link_off:", width="stretch"):
                close_source(st.session_state.db_source)
                st.session_state.db_source = None
                st.session_state.active_table = ""
                _bump_data_version()
                st.rerun()
        else:
            for t in table_list:
                with st.expander(f"{t} ({row_counts.get(t, 0):,})"):
                    st.caption(f"{len(schema_meta[t])} columns")
                    for col in schema_meta[t][:15]:
                        pk_tag = " PK" if col.get("primary_key") else ""
                        st.text(f"{col['column']} : {col['type']}{pk_tag}")
                    if st.button("Remove", key=f"rm_{t}", width="stretch"):
                        st.session_state.tables.pop(t, None)
                        _rebuild_duckdb()
                        _bump_data_version()
                        st.rerun()

        if st.session_state.active_table:
            with st.expander("Preview"):
                try:
                    prev_df = (
                        st.session_state.tables[st.session_state.active_table].head(15)
                        if st.session_state.active_table in st.session_state.tables
                        else fetch_table_preview(con, st.session_state.active_table, dialect=dialect, limit=15)
                    )
                    _render_table(prev_df, max_rows=15)
                except Exception as exc:
                    st.caption(f"Preview unavailable: {exc}")

        if relationships:
            with st.expander(f"Relationships ({len(relationships)})"):
                for r in relationships[:10]:
                    tag = "verified" if r["kind"] == "verified" else "inferred"
                    st.caption(f"{r['from_table']}.{r['from_column']} = {r['to_table']}.{r['to_column']} ({tag})")

    # History grouped by date
    grouped: dict[str, list[dict]] = {}
    for conv in sorted(
        st.session_state.conversations.values(),
        key=lambda c: c.get("updated_at", ""),
        reverse=True,
    ):
        if search_q and search_q not in conv.get("title", "").lower():
            continue
        grouped.setdefault(date_group_label(conv.get("updated_at", "")), []).append(conv)

    first_group = True
    for grp in ("Today", "Yesterday", "Previous 7 Days", "Older"):
        items = grouped.get(grp, [])
        if not items:
            continue
        if first_group:
            st.markdown(
                f'<div class="nav-group-header"><div class="nav-section-label">Chats</div><div class="nav-date-label">{grp}</div></div>',
                unsafe_allow_html=True,
            )
            first_group = False
        else:
            st.markdown(f'<div class="nav-date-label">{grp}</div>', unsafe_allow_html=True)
        for conv in items:
            cid = conv["id"]
            is_active = cid == st.session_state.active_conv_id
            row_key = "active_chat_item" if is_active else f"chat_item_{cid}"
            with st.container(key=row_key, horizontal=True, vertical_alignment="center", gap=None, wrap=False):
                chat_help = conv["title"] if len(conv["title"]) > 24 else None
                if st.button(conv["title"], key=f"open_{cid}", width="stretch", help=chat_help):
                    st.session_state.active_conv_id = cid
                    st.session_state.pending_request = None
                    _persist()
                    st.rerun()
                menu_key = f"chat_menu_mode_{cid}"
                menu_mode = st.session_state.get(menu_key, "menu")
                with st.popover("", icon=":material/more_horiz:", type="tertiary"):
                    with st.container(key=f"chat_menu_body_{cid}"):
                        if menu_mode == "menu":
                            if st.button("Rename", icon=":material/edit:", key=f"act_ren_{cid}", width="stretch"):
                                st.session_state[menu_key] = "rename"
                                st.rerun()
                            if st.button("Delete", icon=":material/delete:", key=f"act_del_{cid}", width="stretch"):
                                st.session_state[menu_key] = "confirm_delete"
                                st.rerun()
                        elif menu_mode == "rename":
                            renamed = st.text_input(
                                "Chat title",
                                value=conv["title"],
                                key=f"ren_{cid}",
                                label_visibility="collapsed",
                            )
                            c_ok, c_no = st.columns(2, gap="small")
                            with c_ok:
                                if st.button("Save", type="primary", key=f"sv_{cid}", width="stretch"):
                                    conv["title"] = renamed.strip() or conv["title"]
                                    st.session_state.pop(menu_key, None)
                                    _persist()
                                    st.rerun()
                            with c_no:
                                if st.button("Cancel", key=f"cn_ren_{cid}", width="stretch"):
                                    st.session_state.pop(menu_key, None)
                                    st.rerun()
                        elif menu_mode == "confirm_delete":
                            st.caption("Delete this chat?")
                            c_del, c_no = st.columns(2, gap="small")
                            with c_del:
                                if st.button("Delete", key=f"dl_{cid}", width="stretch"):
                                    st.session_state.conversations.pop(cid, None)
                                    st.session_state.pop(menu_key, None)
                                    st.session_state.pending_request = None
                                    if st.session_state.active_conv_id == cid:
                                        if st.session_state.conversations:
                                            st.session_state.active_conv_id = next(iter(st.session_state.conversations.keys()))
                                        else:
                                            _create_new_chat()
                                    _persist()
                                    st.rerun()
                            with c_no:
                                if st.button("Cancel", key=f"cn_del_{cid}", width="stretch"):
                                    st.session_state.pop(menu_key, None)
                                    st.rerun()

    # Pinned bottom controls: Settings + Theme toggle
    with st.container(key="sidebar_footer"):
        if st.button("Settings", icon=":material/settings:", width="stretch"):
            _settings_dialog()
        next_theme = "light" if st.session_state.theme == "dark" else "dark"
        t_icon = ":material/light_mode:" if st.session_state.theme == "dark" else ":material/dark_mode:"
        t_label = "Light mode" if st.session_state.theme == "dark" else "Dark mode"
        if st.button(t_label, icon=t_icon, width="stretch"):
            st.session_state.theme = next_theme
            _persist()
            st.rerun()


# --- Minimal Top Bar: Top-Left Model + Provider Selector ---
def _model_trigger_label(model_id: str, provider_name: str) -> str:
    raw = friendly_model_name(model_id).rstrip(".… ") if model_id else ""
    if not raw:
        return provider_name
    p_tok = provider_name.split()[0].lower()
    if p_tok in raw.lower():
        return raw
    return f"{raw} · {provider_name}"


with st.container(key="topbar", horizontal=True, vertical_alignment="center"):
    cur_model = st.session_state.active_model
    provider_name = PROVIDERS[pid]["name"]
    model_label = _model_trigger_label(cur_model, provider_name)
    with st.popover(model_label, type="tertiary"):
        chosen_pid = st.selectbox(
            "Provider",
            PROVIDER_IDS,
            index=PROVIDER_IDS.index(pid),
            format_func=lambda k: PROVIDERS[k]["name"],
            key="topbar_provider",
        )
        if chosen_pid != pid:
            st.session_state.provider_id = chosen_pid
            st.session_state.active_model = get_provider_saved_model(chosen_pid)
            save_active_selection(chosen_pid, st.session_state.active_model)
            st.rerun()

        models_list = st.session_state.provider_models.get(pid, [])
        opts = models_list + (["Custom..."] if "Custom..." not in models_list else [])
        if cur_model and cur_model not in opts:
            opts = [cur_model] + opts
        idx = opts.index(cur_model) if cur_model in opts else 0
        picked = st.selectbox(
            "Model",
            opts,
            index=idx,
            format_func=friendly_model_name,
            help=f"Model ID: {cur_model}" if cur_model else None,
            key=f"topbar_model_{pid}",
        )
        if picked == "Custom...":
            custom_val = st.text_input(
                "Model ID",
                value=cur_model,
                placeholder="org/model-id",
                key=f"tb_custom_{pid}",
            ).strip()
            if custom_val and custom_val != cur_model:
                st.session_state.active_model = custom_val
                save_active_selection(pid, custom_val)
        elif picked != cur_model:
            st.session_state.active_model = picked
            save_active_selection(pid, picked)

        if cur_model:
            with st.expander("Model details", expanded=False):
                st.caption(f"`{cur_model}`")

        if st.button("Refresh models", icon=":material/refresh:", width="stretch", key="tb_refresh_models"):
            with st.spinner("Fetching..."):
                _refresh_provider_models(pid, cur_key, cur_url, force=True)
            st.rerun()


# --- Active Conversation ---
active_conv = st.session_state.conversations.get(st.session_state.active_conv_id)
if active_conv is None:
    _create_new_chat()
    active_conv = st.session_state.conversations[st.session_state.active_conv_id]
messages = active_conv["messages"]
pending_req = st.session_state.get("pending_request")
is_busy = bool(pending_req and pending_req.get("conv_id") == active_conv["id"])
has_active_layout = bool(messages) or is_busy


def _render_unified_composer(disabled: bool = False, placeholder: str = "Ask anything about your data") -> tuple[str | None, list]:
    """Single rounded unified composer with inline Auto / Generate SQL toolbar."""
    with st.container(key="composer_card"):
        val = st.chat_input(
            placeholder,
            accept_file="multiple",
            file_type=["csv", "tsv", "xlsx", "xls", "parquet", "json"],
            disabled=disabled,
            width="stretch",
        )
        with st.container(key="composer_toolbar", horizontal=True, vertical_alignment="center", gap="small"):
            st.session_state.sql_mode = (
                st.segmented_control(
                    "SQL mode",
                    MODES,
                    default=st.session_state.sql_mode if st.session_state.sql_mode in MODES else "Auto",
                    disabled=disabled,
                    label_visibility="collapsed",
                    key="composer_mode_toggle",
                )
                or "Auto"
            )
            if allowed_tables:
                pills_html = "".join(
                    f'<span class="dataset-pill" title="{html.escape(t)}">{html.escape(t)}</span>'
                    for t in sorted(allowed_tables)[:3]
                )
                if len(allowed_tables) > 3:
                    rest = ", ".join(sorted(allowed_tables)[3:])
                    pills_html += f'<span class="dataset-pill" title="{html.escape(rest)}">+{len(allowed_tables) - 3}</span>'
                st.markdown(pills_html, unsafe_allow_html=True)

    if val is None:
        return None, []
    if isinstance(val, str):
        return val.strip(), []
    return (getattr(val, "text", "") or "").strip(), list(getattr(val, "files", None) or [])


pending_slot = None
workspace_slot = st.empty()
if is_busy:
    # Flush any prior welcome-screen DOM immediately before entering blocking SQL execution
    workspace_slot.empty()
with workspace_slot.container():
    if not has_active_layout:
        # Empty screen: heading + subtitle + composer + conditional prompt centered together
        with st.container(key="empty_stage"):
            st.markdown(
                '<h1 class="welcome-heading">Ask your data anything.</h1>'
                '<p class="welcome-subtitle">Natural language. Intelligent SQL.</p>',
                unsafe_allow_html=True,
            )
            text_in, files_in = _render_unified_composer(disabled=False, placeholder="Ask anything about your data")
            if allowed_tables:
                conn_label = f"Connected: {', '.join(sorted(allowed_tables)[:3])}" + (f" (+{len(allowed_tables) - 3})" if len(allowed_tables) > 3 else "")
                st.markdown(f'<div class="meta-caption empty-conn-prompt">{html.escape(conn_label)}</div>', unsafe_allow_html=True)
                with st.container(key="suggestion_row", horizontal=True, horizontal_alignment="center", wrap=True, gap="small"):
                    for label, icon, prompt_text in QUICK_SUGGESTIONS:
                        if st.button(label, icon=icon, key=f"qs_{label}"):
                            st.session_state.pending_prompt = prompt_text
                            st.rerun()
            else:
                st.markdown(
                    '<div class="meta-caption empty-conn-prompt">No data source connected — use <strong>+</strong> or <strong>Data sources</strong> to start.</div>',
                    unsafe_allow_html=True,
                )
            notice = st.session_state.pop("composer_notice", "")
            if notice:
                st.warning(notice)

        st.markdown(
            '<div class="empty-footer-pin">AI-generated SQL can contain errors. Verify important results.</div>',
            unsafe_allow_html=True,
        )
    else:
        with st.container(key="messages_stream"):
            if active_conv.get("dataset_names") and not allowed_tables:
                st.info(
                    f"Previous dataset ({', '.join(active_conv['dataset_names'][:3])}) is not currently connected. "
                    "Open Data sources to reconnect."
                )
            for i, msg in enumerate(messages):
                if msg["role"] == "user":
                    safe_txt = html.escape(msg["content"])
                    st.markdown(f'<div class="user-bubble-row"><div class="user-bubble">{safe_txt}</div></div>', unsafe_allow_html=True)
                    if i == len(messages) - 1 and not is_busy:
                        with st.chat_message("assistant"):
                            st.warning("No assistant response was recorded for this question.")
                            if st.button("Run question", icon=":material/play_arrow:", key=f"recover_{active_conv['id']}_{i}"):
                                st.session_state.pending_request = {
                                    "conv_id": active_conv["id"],
                                    "question": msg["content"],
                                    "mode": st.session_state.sql_mode,
                                    "reuse_last_user": True,
                                }
                                st.rerun()
                else:
                    with st.chat_message("assistant"):
                        _render_assistant(msg, i, con, allowed_tables, dialect)

            pending_slot = st.empty()
            notice = st.session_state.pop("composer_notice", "")
            if notice:
                st.warning(notice)

        with st.container(key="bottom_dock"):
            text_in, files_in = _render_unified_composer(disabled=is_busy, placeholder="Ask a follow-up question")
            st.markdown(
                '<div class="app-footer">AI-generated SQL can contain errors. Verify important results.</div>',
                unsafe_allow_html=True,
            )

        if st.session_state.pop("scroll_to_bottom", False):
            st.html(
                "<script>try{const el=document.querySelector('.st-key-messages_stream');"
                "if(el){requestAnimationFrame(()=>{el.scrollTop=el.scrollHeight;});}}catch(e){}</script>",
                unsafe_allow_javascript=True,
            )


# --- Phase 1: Handle File Attachments & New Question Submission ---
if files_in:
    _, err = _attach_files(files_in)
    if err:
        st.session_state.composer_notice = err
        st.rerun()
    elif not text_in:
        st.rerun()
    else:
        con, dialect, allowed_tables, schema_meta, relationships, row_counts = _current_data_context()

incoming_q: str | None = None
if not is_busy:
    if st.session_state.pending_prompt:
        incoming_q = st.session_state.pending_prompt
        st.session_state.pending_prompt = None
    elif text_in:
        incoming_q = text_in

if incoming_q and not is_busy:
    if not allowed_tables:
        st.session_state.composer_notice = "Please upload a dataset or connect a database first."
        st.rerun()
    else:
        if not active_conv["messages"]:
            active_conv["title"] = incoming_q[:42].strip()
        active_conv["dataset_names"] = sorted(allowed_tables)
        active_conv["updated_at"] = datetime.now().isoformat()
        active_conv["messages"].append({"role": "user", "content": incoming_q})
        st.session_state.pending_request = {
            "conv_id": active_conv["id"],
            "question": incoming_q,
            "mode": st.session_state.sql_mode,
            "reuse_last_user": False,
        }
        st.session_state.scroll_to_bottom = True
        _persist()
        st.rerun()


# --- Phase 2: Execute Pending Request inside Active Assistant Slot ---
if is_busy and pending_slot is not None:
    req_question = pending_req["question"]
    req_mode = pending_req.get("mode", st.session_state.sql_mode)
    prior_history = (
        list(active_conv["messages"][:-1])
        if active_conv["messages"] and active_conv["messages"][-1].get("role") == "user"
        else list(active_conv["messages"])
    )
    provider_cfg = {
        "provider_id": pid,
        "api_key": get_provider_api_key(pid),
        "base_url": get_provider_base_url(pid),
        "model": st.session_state.active_model,
    }

    with pending_slot.container():
        with st.chat_message("assistant"):
            status_holder = st.empty()

            def _update_status(text: str) -> None:
                status_holder.markdown(
                    f'<div class="loading-status"><span class="loading-dot" aria-hidden="true"></span>'
                    f'<span>{html.escape(text)}</span></div>',
                    unsafe_allow_html=True,
                )

            _update_status("Understanding question...")
            try:
                if not allowed_tables:
                    res = {
                        "success": False,
                        "error_type": "data",
                        "error": "No dataset or database is currently connected.",
                    }
                else:
                    src_id = _source_scope_id()
                    qs = st.session_state.query_settings
                    is_local_src = dialect in ("duckdb", "sqlite") and not (
                        st.session_state.db_source and st.session_state.db_source.get("dialect") in ("postgresql", "mysql", "mssql")
                    )
                    eff_ttl = (
                        LOCAL_CACHE_TTL_SECONDS
                        if (qs.get("enable_cache", True) and is_local_src)
                        else int(qs.get("remote_cache_ttl", 0))
                    )
                    res = run_sql_agent(
                        provider_cfg=provider_cfg,
                        con=con,
                        allowed_tables=allowed_tables,
                        schema_meta=schema_meta,
                        relationships=relationships,
                        row_counts=row_counts,
                        tables=st.session_state.tables if not st.session_state.db_source else None,
                        dialect=dialect,
                        question=req_question,
                        history=prior_history,
                        mode=req_mode,
                        share_schema=st.session_state.privacy["share_schema"],
                        share_samples=st.session_state.privacy["share_samples"],
                        share_results=st.session_state.privacy["share_results"],
                        glossary=st.session_state.glossaries.get(src_id, []),
                        structured_context=active_conv.get("structured_context"),
                        source_id=src_id,
                        data_version=st.session_state.data_version,
                        cache_ttl=eff_ttl,
                        max_schema_tables=int(qs.get("max_schema_tables", 8)),
                        run_explain=bool(qs.get("run_explain", True)),
                        on_status=_update_status,
                    )
            except Exception as exc:
                res = {
                    "success": False,
                    "error_type": "unexpected",
                    "error": redact_secrets(f"Unexpected error: {exc}", provider_cfg["api_key"]),
                }
            finally:
                st.session_state.pending_request = None

    if res.get("success"):
        if res.get("structured_context"):
            active_conv["structured_context"] = res["structured_context"]
        active_conv["source_id"] = _source_scope_id()
        insight_text = res.get("insight", "")
        if not insight_text and not res.get("sql") and res.get("df") is None and not res.get("queries"):
            insight_text = "Completed with no rows or additional explanation returned."
        asst_msg = {
            "role": "assistant",
            "source_id": active_conv["source_id"],
            "question": req_question,
            "mode": res.get("mode", req_mode),
            "executed": res.get("executed", False),
            "sql": res.get("sql", ""),
            "df": res.get("df"),
            "row_count": res.get("row_count"),
            "truncated": res.get("truncated", False),
            "exec_ms": res.get("exec_ms"),
            "cached": res.get("cached", False),
            "chart_hint": res.get("chart_hint", ""),
            "kpis": res.get("kpis", []),
            "queries": res.get("queries"),
            "insight": insight_text,
            "warnings": res.get("warnings", []),
            "assumptions": res.get("assumptions", []),
            "verification": res.get("verification", {}),
            "plan_notes": res.get("plan_notes", ""),
            "steps": res.get("steps", []),
            "retries": res.get("retries", 0),
            "attempts": res.get("attempts", []),
            "ai_calls": res.get("ai_calls", 0),
            "token_usage": res.get("token_usage", {}),
        }
    else:
        asst_msg = {
            "role": "assistant",
            "source_id": _source_scope_id(),
            "question": req_question,
            "error_type": res.get("error_type", "sql"),
            "error": res.get("error") or "Could not complete SQL request.",
            "sql": res.get("sql", ""),
            "attempts": res.get("attempts", []),
        }

    active_conv["messages"].append(asst_msg)
    st.session_state.scroll_to_bottom = True
    _persist()
    st.rerun()
