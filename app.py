"""Local, single-user Text-to-SQL workspace. Run: python app.py."""
from __future__ import annotations

import argparse
import io
import json
import threading
import uuid
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

import pandas as pd
import plotly.io as pio
from fastapi import Body, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

import providers as p
import sql_engine as sql
import storage
from ai_agent import MODES, execute_generated_sql, run_sql_agent
from visualization import build_chart, compatible_chart_types

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"
UPLOAD_LIMIT = sql.MAX_UPLOAD_MB * 1024 * 1024


def frame_data(df):
    if not isinstance(df, pd.DataFrame):
        return None
    return json.loads(df.to_json(orient="split", date_format="iso", index=False))


def public_message(msg):
    result = storage.serialize_message({**msg, "df": None, "queries": [{**q, "df": None} for q in msg.get("queries") or []]})
    # Live results retain the entire bounded result; disk history still uses storage's limits.
    result.pop("df_records", None)
    result["table"] = frame_data(msg.get("df"))
    result["chart_types"] = compatible_chart_types(msg.get("df"))
    result["attempts"] = msg.get("attempts", [])
    for item, original in zip(result.get("queries", []), msg.get("queries") or []):
        item.pop("df_records", None)
        item["table"] = frame_data(original.get("df"))
    return result


def fail(message, status=400):
    raise HTTPException(status_code=status, detail=p.redact_secrets(message))


class Workspace:
    """One local workspace. Serialize mutations; long AI requests run in a worker."""

    def __init__(self):
        initial = storage.load_local_state()
        self.lock = threading.RLock()
        self.theme = initial.get("theme", "light")
        if self.theme not in ("light", "dark"):
            self.theme = "light"
        self.privacy = {"share_schema": True, "share_samples": False, "share_results": False}
        self.privacy.update(initial.get("privacy") or {})
        self.settings = {**storage.DEFAULT_QUERY_SETTINGS, **(initial.get("query_settings") or {})}
        self.glossaries = initial.get("glossaries") or {}
        self.chats = {}
        for c in initial.get("conversations", []):
            if c.get("id"):
                self.chats[c["id"]] = {**c, "messages": [storage.hydrate_message(m) for m in c.get("messages", [])]}
        self.active = initial.get("active_conv_id")
        if self.active not in self.chats:
            self.active = next(iter(self.chats), None)
        if not self.active:
            self.new_chat()
        self.tables = {}
        self.db = None
        self.con = None
        self.meta = {}
        self.rels = []
        self.counts = {}
        self.revision = uuid.uuid4().hex
        self.job = None
        self.models = {}

    def persist(self):
        storage.save_local_state(self.theme, self.privacy, self.chats, self.active,
                                 glossaries=self.glossaries, query_settings=self.settings)

    def new_chat(self):
        if self.active in self.chats and not self.chats[self.active]["messages"]:
            return
        c = storage.make_conversation()
        self.chats[c["id"]] = c
        self.active = c["id"]

    def idle(self):
        if self.job:
            fail("A query is running. Wait for it to finish.", 409)

    @property
    def dialect(self):
        return self.db["dialect"] if self.db else "duckdb"

    @property
    def scope(self):
        if self.db:
            return self.db.get("source_id", f"{self.dialect}:{self.db['label']}")
        return "local:" + ",".join(sorted(self.tables)) if self.tables else "default"

    @property
    def source_id(self):
        return f"{self.scope}:{self.revision}"

    def replace_source(self, tables=None, db=None):
        """Construct new source before releasing the previous one."""
        tables = tables or {}
        con = db["conn"] if db else (sql.build_duckdb_connection(tables) if tables else None)
        try:
            _, meta, rels = sql.get_schema_info(con, tables, include_samples=False, db_source=db)
        except Exception:
            if db:
                sql.close_source(db)
            elif con is not None:
                con.close()
            raise
        if self.db:
            sql.close_source(self.db)
        elif self.con is not None:
            self.con.close()
        self.tables, self.db, self.con, self.meta, self.rels = tables, db, con, meta, rels
        self.counts = db.get("row_counts", {}) if db else {k: len(v) for k, v in tables.items()}
        self.revision = uuid.uuid4().hex
        sql.QUERY_CACHE.clear()
        sql.SCHEMA_CACHE.clear()

    def provider(self, pid=None):
        pid = pid or p.get_active_provider_id()
        if pid not in p.PROVIDERS:
            fail("Unknown AI provider.")
        spec = p.PROVIDERS[pid]
        return {
            "id": pid, "name": spec["name"], "local": spec["local"],
            "requires_key": spec["requires_key"], "has_key": bool(p.get_provider_api_key(pid)),
            "base_url": p.get_provider_base_url(pid), "model": p.get_provider_saved_model(pid),
            "models": self.models.get(pid, []),
        }

    def snapshot(self):
        c = self.chats[self.active]
        return {
            "theme": self.theme, "privacy": self.privacy, "query_settings": self.settings,
            "provider": self.provider(), "providers": [{"id": k, "name": v["name"]} for k, v in p.PROVIDERS.items()],
            "chats": [{"id": v["id"], "title": v.get("title", "New chat"), "updated_at": v.get("updated_at", ""),
                       "group": storage.date_group_label(v.get("updated_at", ""))}
                      for v in sorted(self.chats.values(), key=lambda v: v.get("updated_at", ""), reverse=True)],
            "active": {"id": c["id"], "title": c.get("title", "New chat"), "dataset_names": c.get("dataset_names", []),
                       "messages": [public_message(m) for m in c["messages"]]},
            "data": {"label": self.db["label"] if self.db else "Uploaded files", "dialect": self.dialect,
                     "database": bool(self.db), "tables": self.meta, "counts": self.counts, "relationships": self.rels,
                     "source_id": self.source_id},
            "glossary": self.glossaries.get(self.scope, []), "job": self.job,
        }

    def start(self, question, mode, retry=False):
        self.idle()
        if not self.meta:
            fail("Connect a dataset or database first.")
        if mode not in MODES:
            fail("Invalid query mode.")
        c = self.chats[self.active]
        messages = c["messages"]
        if retry:
            if not messages:
                fail("No question to retry.")
            last = messages[-1]
            if last.get("role") == "assistant" and last.get("error") and len(messages) >= 2 and messages[-2].get("role") == "user":
                messages.pop()
            elif last.get("role") != "user":
                fail("Only the latest failed or unanswered question can be retried.")
            question = messages[-1]["content"]
        else:
            question = question.strip()
            if not question or len(question) > 12000:
                fail("Enter a question of up to 12,000 characters.")
            if messages and messages[-1].get("role") == "user":
                messages.append({"role": "assistant", "error": "This earlier question was not completed.", "question": messages[-1]["content"]})
            if not messages:
                c["title"] = question[:64]
            messages.append({"role": "user", "content": question})
        c["updated_at"] = datetime.now().isoformat()
        c["dataset_names"] = sorted(self.meta)
        self.job = {"chat_id": self.active, "status": "Understanding question…"}
        self.persist()
        threading.Thread(target=self._answer, args=(c, question, mode, list(messages[:-1])), daemon=True).start()

    def _answer(self, c, question, mode, history):
        pid = p.get_active_provider_id()
        key = p.get_provider_api_key(pid)
        cfg = {"provider_id": pid, "api_key": key, "base_url": p.get_provider_base_url(pid), "model": p.get_provider_saved_model(pid)}
        def status(value):
            with self.lock:
                if self.job:
                    self.job = {**self.job, "status": p.redact_secrets(value, key)}
        try:
            ttl = (sql.LOCAL_CACHE_TTL_SECONDS if self.settings["enable_cache"] and self.dialect in ("sqlite", "duckdb")
                   else self.settings["remote_cache_ttl"] if self.dialect not in ("sqlite", "duckdb") else 0)
            result = run_sql_agent(
                provider_cfg=cfg, con=self.con, allowed_tables=set(self.meta), schema_meta=self.meta,
                relationships=self.rels, row_counts=self.counts, tables=None if self.db else self.tables,
                dialect=self.dialect, question=question, history=history, mode=mode,
                share_schema=self.privacy["share_schema"], share_samples=self.privacy["share_samples"],
                share_results=self.privacy["share_results"], glossary=self.glossaries.get(self.scope, []),
                structured_context=c.get("structured_context"), source_id=self.source_id, data_version=self.revision,
                cache_ttl=ttl, max_schema_tables=self.settings["max_schema_tables"],
                run_explain=self.settings["run_explain"], on_status=status)
            result.pop("success", None)
        except Exception as exc:
            result = {"error": p.redact_secrets(str(exc), key), "error_type": "unexpected"}
        with self.lock:
            # Always store a terminal assistant turn, including API failures.
            result = {**result, "role": "assistant", "source_id": self.source_id, "question": question, "mode": result.get("mode", mode)}
            if result.get("structured_context"):
                c["structured_context"] = result.pop("structured_context")
            c["source_id"] = self.source_id
            c["messages"].append(result)
            c["updated_at"] = datetime.now().isoformat()
            self.job = None
            self.persist()

    def message(self, cid, idx):
        try:
            if idx < 0:
                raise IndexError
            m = self.chats[cid]["messages"][idx]
            if m.get("role") != "assistant":
                raise IndexError
            return m
        except (KeyError, IndexError):
            fail("Result not found.", 404)


def create_app():
    w = Workspace()
    app = FastAPI(title="Text-to-SQL Agent", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.workspace = w

    @app.middleware("http")
    async def local_only(request: Request, call_next):
        # Prevent cross-site requests / DNS rebinding against the credential-bearing local service.
        host = request.headers.get("host", "")
        try:
            hostname = urlsplit("//" + host).hostname
        except ValueError:
            return JSONResponse({"detail": "Invalid Host header."}, 400)
        if hostname not in {"localhost", "127.0.0.1", "::1"}:
            return JSONResponse({"detail": "Local access only."}, 403)
        if request.url.path.startswith("/api/"):
            origin = request.headers.get("origin")
            if origin and urlsplit(origin).netloc != host:
                return JSONResponse({"detail": "Cross-origin requests are not allowed."}, 403)
            if request.method not in {"GET", "HEAD"} and request.headers.get("x-local-app") != "1":
                return JSONResponse({"detail": "Invalid local request."}, 403)
            size = request.headers.get("content-length")
            if size and (not size.isdigit() or int(size) > 2 * UPLOAD_LIMIT + 1024 * 1024):
                return JSONResponse({"detail": "Upload exceeds the 200 MB request limit."}, 413)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Cache-Control"] = "no-store"
        if request.url.path == "/":
            response.headers["Content-Security-Policy"] = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
                "img-src 'self' data: blob:; font-src 'self' data:; connect-src 'self'; worker-src blob:; "
                "object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        return response

    @app.exception_handler(Exception)
    async def unexpected(request, exc):
        return JSONResponse({"detail": "The request failed. Check the input and try again."}, 500)

    @app.get("/")
    def home():
        return FileResponse(WEB / "index.html")

    @app.get("/plotly.js")
    def plotly_script():
        import plotly
        return FileResponse(Path(plotly.__file__).parent / "package_data" / "plotly.min.js", media_type="text/javascript")

    @app.get("/api/state")
    def state():
        with w.lock:
            return w.snapshot()

    @app.get("/api/status")
    def status():
        with w.lock:
            return {"job": w.job}

    @app.post("/api/chat")
    def chat(data: dict = Body(...)):
        with w.lock:
            w.idle()
            action, cid = data.get("action"), data.get("id")
            if action == "new":
                w.new_chat()
            elif action == "clear":
                w.chats.clear()
                w.active = None
                w.new_chat()
            elif cid not in w.chats:
                fail("Chat not found.", 404)
            elif action == "open":
                w.active = cid
            elif action == "rename":
                title = str(data.get("title", "")).strip()
                if not title:
                    fail("Enter a chat name.")
                w.chats[cid]["title"] = title[:100]
            elif action == "delete":
                del w.chats[cid]
                if w.active == cid:
                    w.active = next(iter(w.chats), None)
                    if not w.active:
                        w.new_chat()
            else:
                fail("Unknown chat action.")
            w.persist()
            return w.snapshot()

    @app.post("/api/ask")
    def ask(data: dict = Body(...)):
        with w.lock:
            w.start(str(data.get("question", "")), data.get("mode", "Auto"), bool(data.get("retry")))
            return w.snapshot()

    @app.post("/api/upload")
    def upload(files: list[UploadFile] = File(...), replace: bool = Form(False)):
        with w.lock:
            w.idle()
            if not files or len(files) > 20:
                fail("Choose between 1 and 20 files.")
            buffers = []
            total = 0
            try:
                for f in files:
                    raw = f.file.read(UPLOAD_LIMIT + 1)
                    total += len(raw)
                    if len(raw) > UPLOAD_LIMIT or total > 2 * UPLOAD_LIMIT:
                        fail("File too large. Limit: 100 MB per file, 200 MB total.", 413)
                    buffer = io.BytesIO(raw)
                    buffer.name = Path(f.filename or "dataset").name
                    buffers.append(buffer)
                existing = {} if replace or w.db else w.tables
                loaded = sql.load_uploaded_files(buffers, set(existing))
                if not loaded:
                    fail("No tables were found in the files.")
                w.replace_source({**existing, **loaded})
            except HTTPException:
                raise
            except Exception as exc:
                fail(f"Upload failed: {exc}")
            finally:
                for f in files:
                    f.file.close()
            return w.snapshot()

    @app.post("/api/database")
    def database(data: dict = Body(...)):
        with w.lock:
            w.idle()
            config = data.get("config") or {}
            try:
                db = sql.connect_external_db(str(data.get("type")), config)
                w.replace_source(db=db)
            except Exception as exc:
                fail("Connection failed: " + p.redact_secrets(str(exc), str(config.get("password", ""))))
            return w.snapshot()

    @app.post("/api/source/remove")
    def remove_source(data: dict = Body(...)):
        with w.lock:
            w.idle()
            table = data.get("table")
            if table:
                if w.db or table not in w.tables:
                    fail("Table not found.")
                w.replace_source({k: v for k, v in w.tables.items() if k != table})
            else:
                w.replace_source()
            return w.snapshot()

    @app.get("/api/preview")
    def preview(table: str):
        with w.lock:
            w.idle()
            if table not in w.meta:
                fail("Table not found.", 404)
            try:
                df = w.tables[table].head(25) if table in w.tables else sql.fetch_table_preview(w.con, table, w.dialect, 25)
                return frame_data(df)
            except Exception:
                fail("Table preview is unavailable.")

    @app.get("/api/provider/{pid}")
    def provider(pid: str):
        with w.lock:
            return w.provider(pid)

    @app.post("/api/provider")
    def provider_action(data: dict = Body(...)):
        with w.lock:
            w.idle()
            pid = str(data.get("id", ""))
            if pid not in p.PROVIDERS:
                fail("Unknown AI provider.")
            spec = p.PROVIDERS[pid]
            action = data.get("action", "save")
            if action == "remove":
                p.remove_env_value(spec["key_env"])
                w.models.pop(pid, None)
                return w.provider(pid)
            key = str(data.get("key") or "").strip() or p.get_provider_api_key(pid)
            model = str(data.get("model") or "").strip()
            url = str(data.get("base_url") or spec["base_url"]).strip().rstrip("/")
            if any(c in value for value in (key, model, url) for c in ("\r", "\n", "\x00")):
                fail("Configuration must be a single line.")
            try:
                parsed = urlsplit(url)
                if parsed.username or parsed.password or parsed.query or parsed.fragment or not parsed.hostname or (
                    parsed.scheme != "https" and not (parsed.scheme == "http" and parsed.hostname in {"localhost", "127.0.0.1", "::1"})):
                    fail("Use HTTPS or a loopback HTTP endpoint without embedded credentials.")
            except ValueError:
                fail("Invalid base URL.")
            if action == "save":
                if data.get("key"):
                    p.save_env_value(spec["key_env"], key)
                p.save_env_value(spec["url_env"], url)
                if model:
                    p.save_env_value(spec["model_env"], model)
                else:
                    p.remove_env_value(spec["model_env"])
                p.save_active_selection(pid, model)
                w.models.pop(pid, None)
                return w.snapshot()
            if spec["requires_key"] and not key:
                fail("Enter an API key first.")
            try:
                if action == "discover":
                    models = p.list_models(pid, key, url)
                    w.models[pid] = models
                    return {"models": models}
                if action == "test":
                    ok, message = p.test_connection(pid, key, url, model)
                    return {"ok": ok, "message": p.redact_secrets(message, key)}
            except Exception as exc:
                fail(p.format_provider_error(exc, pid, key))
            fail("Unknown provider action.")

    @app.post("/api/preferences")
    def preferences(data: dict = Body(...)):
        with w.lock:
            w.idle()
            if data.get("theme") in ("light", "dark"):
                w.theme = data["theme"]
            for k in w.privacy:
                if k in (data.get("privacy") or {}):
                    w.privacy[k] = bool(data["privacy"][k])
            settings = data.get("query_settings") or {}
            for k in ("enable_cache", "run_explain"):
                if k in settings:
                    w.settings[k] = bool(settings[k])
            for k, lo, hi in (("remote_cache_ttl", 0, 300), ("max_schema_tables", 3, 30)):
                if k in settings:
                    try:
                        w.settings[k] = max(lo, min(hi, int(settings[k])))
                    except (ValueError, TypeError):
                        fail("Invalid numeric setting.")
            if data.get("clear_cache"):
                sql.QUERY_CACHE.clear()
                sql.SCHEMA_CACHE.clear()
                w.models.clear()
            w.persist()
            return w.snapshot()

    @app.post("/api/glossary")
    def glossary(data: dict = Body(...)):
        with w.lock:
            w.idle()
            if not w.meta:
                fail("Connect a data source before editing its glossary.")
            items = w.glossaries.setdefault(w.scope, [])
            if data.get("action") == "remove":
                try:
                    idx = int(data.get("index"))
                    if idx < 0:
                        raise IndexError
                    items.pop(idx)
                except (ValueError, TypeError, IndexError):
                    fail("Glossary entry not found.")
            else:
                term = str(data.get("term", "")).strip()
                expr = str(data.get("expression", "")).strip()
                if not term:
                    fail("Enter a business term.")
                if expr:
                    ok, expr = sql.validate_glossary_expression(expr, w.dialect)
                    if not ok:
                        fail(expr)
                items.append({"term": term, "expression": expr, "preferred_date_col": str(data.get("preferred_date_col", "")),
                              "description": str(data.get("description", ""))})
            w.persist()
            return w.snapshot()

    @app.post("/api/result/{cid}/{idx}/run")
    def run(cid: str, idx: int):
        with w.lock:
            w.idle()
            m = w.message(cid, idx)
            if not w.meta or m.get("source_id") != w.source_id:
                fail("This SQL belongs to a previous data connection. Generate it again on the current source.")
            if not m.get("sql") or m.get("executed"):
                fail("No pending SQL to execute.")
            res = execute_generated_sql(w.con, m["sql"], set(w.meta), w.dialect)
            ok = bool(res.pop("success", False))
            if ok:
                m.pop("error", None)
                m.pop("error_type", None)
            m.update(res)
            w.persist()
            return w.snapshot()

    @app.get("/api/result/{cid}/{idx}/chart")
    def chart(cid: str, idx: int, kind: str = "Auto"):
        with w.lock:
            m = w.message(cid, idx)
            if kind not in compatible_chart_types(m.get("df")):
                fail("Chart type is not available.")
            fig = build_chart(m.get("df"), chart_type=kind, theme=w.theme)
            return JSONResponse(json.loads(pio.to_json(fig)) if fig else None)

    @app.get("/api/result/{cid}/{idx}/export")
    def export(cid: str, idx: int, format: str = "csv", kind: str = "Auto"):
        with w.lock:
            m = w.message(cid, idx)
            df = m.get("df")
            if format == "sql" and m.get("sql"):
                content, mime = m["sql"].encode(), "text/plain"
            elif format == "csv" and isinstance(df, pd.DataFrame):
                content, mime = sql.df_to_csv_bytes(df), "text/csv"
            elif format == "xlsx" and isinstance(df, pd.DataFrame):
                content, mime = sql.df_to_excel_bytes(df), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            elif format == "html" and isinstance(df, pd.DataFrame):
                fig = build_chart(df, chart_type=kind, theme=w.theme)
                if fig is None:
                    fail("No chart is available.")
                content, mime = fig.to_html(full_html=True, include_plotlyjs=True).encode(), "text/html"
            else:
                fail("Export unavailable.")
            return Response(content, media_type=mime, headers={"Content-Disposition": f'attachment; filename="result-{idx+1}.{format}"'})

    app.mount("/static", StaticFiles(directory=WEB), name="static")
    return app


if __name__ == "__main__":
    import uvicorn
    parser = argparse.ArgumentParser(description="Start the local Text-to-SQL Agent")
    parser.add_argument("--port", type=int, default=8501)
    args = parser.parse_args()
    print(f"Open http://127.0.0.1:{args.port}")
    uvicorn.run(create_app(), host="127.0.0.1", port=args.port, access_log=False)
