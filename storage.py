import json
import uuid
from datetime import datetime, timedelta
from pathlib import Path
import pandas as pd
from providers import redact_secrets

STATE_PATH = Path(__file__).resolve().parent / ".analyst_state.json"

DEFAULT_QUERY_SETTINGS = {
    "enable_cache": True,
    "remote_cache_ttl": 0,  # 0 = disabled by default for remote DB freshness safety
    "max_schema_tables": 8,
    "run_explain": True,
}


def load_local_state() -> dict:
    """Load non-secret settings, glossary, and conversations from local JSON state."""
    if not STATE_PATH.exists():
        return {}
    try:
        data = json.loads(STATE_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def serialize_message(msg: dict) -> dict:
    """Serialize a chat message without Plotly objects, large tables, or secrets."""
    clean = {
        "role": msg.get("role", "assistant"),
        "source_id": msg.get("source_id", ""),
        "content": redact_secrets(str(msg.get("content", ""))) if msg.get("role") == "user" else "",
        "mode": msg.get("mode", ""),
        "sql": msg.get("sql", ""),
        "executed": bool(msg.get("executed", bool(msg.get("df") is not None))),
        "insight": redact_secrets(str(msg.get("insight", ""))),
        "kpis": msg.get("kpis", []),
        "warnings": msg.get("warnings", []),
        "assumptions": msg.get("assumptions", []),
        "verification": msg.get("verification", {}),
        "plan_notes": msg.get("plan_notes", ""),
        "chart_hint": msg.get("chart_hint", ""),
        "cached": bool(msg.get("cached", False)),
        "token_usage": msg.get("token_usage", {}),
        "ai_calls": int(msg.get("ai_calls", 0) or 0),
        "steps": msg.get("steps", []),
        "retries": int(msg.get("retries", 0) or 0),
        "exec_ms": msg.get("exec_ms"),
        "row_count": msg.get("row_count"),
        "error": redact_secrets(str(msg.get("error", ""))),
        "error_type": msg.get("error_type", ""),
        "truncated": bool(msg.get("truncated", False)),
        "question": msg.get("question", ""),
    }
    df = msg.get("df")
    if isinstance(df, pd.DataFrame) and not df.empty:
        clean["df_records"] = json.loads(df.head(100).to_json(orient="records", date_format="iso"))
    if msg.get("queries"):
        clean["queries"] = [
            {
                "title": q["title"],
                "sql": q["sql"],
                "exec_ms": q.get("exec_ms"),
                "truncated": bool(q.get("truncated", False)),
                "df_records": json.loads(q["df"].head(50).to_json(orient="records", date_format="iso"))
                if isinstance(q.get("df"), pd.DataFrame) and not q["df"].empty
                else [],
            }
            for q in msg["queries"]
        ]
    return clean


def hydrate_message(raw: dict) -> dict:
    msg = dict(raw)
    if "df_records" in msg:
        msg["df"] = pd.DataFrame(msg.pop("df_records"))
    if msg.get("queries"):
        hydrated = []
        for q in msg["queries"]:
            hq = dict(q)
            hq["df"] = pd.DataFrame(hq.pop("df_records", []))
            hydrated.append(hq)
        msg["queries"] = hydrated
    return msg


def save_local_state(
    theme: str,
    privacy: dict,
    conversations: dict,
    active_conv_id: str | None,
    glossaries: dict | None = None,
    query_settings: dict | None = None,
) -> None:
    """Persist non-secret preferences, scoped business glossary, and bounded conversations."""
    try:
        convs_out = []
        for cid, conv in sorted(conversations.items(), key=lambda item: item[1].get("updated_at", ""), reverse=True)[:50]:
            convs_out.append(
                {
                    "id": cid,
                    "title": conv.get("title", "New chat"),
                    "updated_at": conv.get("updated_at", datetime.now().isoformat()),
                    "dataset_names": conv.get("dataset_names", []),
                    "source_id": conv.get("source_id", ""),
                    "structured_context": conv.get("structured_context", {}),
                    "messages": [serialize_message(m) for m in conv.get("messages", [])[-40:]],
                }
            )
        payload = {
            "theme": theme if theme in ("dark", "light") else "dark",
            "privacy": {
                "share_schema": bool(privacy.get("share_schema", True)),
                "share_samples": bool(privacy.get("share_samples", False)),
                "share_results": bool(privacy.get("share_results", False)),
            },
            "query_settings": {**DEFAULT_QUERY_SETTINGS, **(query_settings or {})},
            "glossaries": glossaries if isinstance(glossaries, dict) else {},
            "conversations": convs_out,
            "active_conv_id": active_conv_id,
        }
        temp = STATE_PATH.with_suffix(".json.tmp")
        temp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        temp.replace(STATE_PATH)
    except Exception:
        pass


def make_conversation(title: str = "New chat") -> dict:
    cid = str(uuid.uuid4())[:8]
    return {
        "id": cid,
        "title": title,
        "updated_at": datetime.now().isoformat(),
        "dataset_names": [],
        "source_id": "",
        "structured_context": {},
        "messages": [],
    }


def date_group_label(iso_ts: str) -> str:
    try:
        dt = datetime.fromisoformat(iso_ts).date()
    except Exception:
        return "Older"
    today = datetime.now().date()
    if dt == today:
        return "Today"
    if dt == today - timedelta(days=1):
        return "Yesterday"
    if dt >= today - timedelta(days=7):
        return "Previous 7 Days"
    return "Older"
