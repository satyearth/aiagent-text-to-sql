import hashlib
import os
import re
from pathlib import Path
import httpx2
from dotenv import dotenv_values, load_dotenv, set_key, unset_key
from openai import APIConnectionError, APIError, APIStatusError, APITimeoutError, OpenAI

ENV_PATH = Path(__file__).resolve().parent / ".env"
load_dotenv(ENV_PATH, override=False)

# Universal provider registry. API keys are strictly isolated per provider env var.
PROVIDERS: dict[str, dict] = {
    "nvidia": {
        "name": "NVIDIA NIM",
        "kind": "openai",
        "base_url": "https://integrate.api.nvidia.com/v1",
        "key_env": "NVIDIA_API_KEY",
        "url_env": "NVIDIA_BASE_URL",
        "model_env": "NVIDIA_MODEL",
        "requires_key": True,
        "local": False,
        "supports_discovery": True,
    },
    "openai": {
        "name": "OpenAI",
        "kind": "openai",
        "base_url": "https://api.openai.com/v1",
        "key_env": "OPENAI_API_KEY",
        "url_env": "OPENAI_BASE_URL",
        "model_env": "OPENAI_MODEL",
        "requires_key": True,
        "local": False,
        "supports_discovery": True,
    },
    "anthropic": {
        "name": "Anthropic Claude",
        "kind": "anthropic",
        "base_url": "https://api.anthropic.com",
        "key_env": "ANTHROPIC_API_KEY",
        "url_env": "ANTHROPIC_BASE_URL",
        "model_env": "ANTHROPIC_MODEL",
        "requires_key": True,
        "local": False,
        "supports_discovery": True,
    },
    "gemini": {
        "name": "Google Gemini",
        "kind": "gemini",
        "base_url": "https://generativelanguage.googleapis.com/v1beta",
        "key_env": "GEMINI_API_KEY",
        "url_env": "GEMINI_BASE_URL",
        "model_env": "GEMINI_MODEL",
        "requires_key": True,
        "local": False,
        "supports_discovery": True,
    },
    "deepseek": {
        "name": "DeepSeek",
        "kind": "openai",
        "base_url": "https://api.deepseek.com/v1",
        "key_env": "DEEPSEEK_API_KEY",
        "url_env": "DEEPSEEK_BASE_URL",
        "model_env": "DEEPSEEK_MODEL",
        "requires_key": True,
        "local": False,
        "supports_discovery": True,
    },
    "groq": {
        "name": "Groq",
        "kind": "openai",
        "base_url": "https://api.groq.com/openai/v1",
        "key_env": "GROQ_API_KEY",
        "url_env": "GROQ_BASE_URL",
        "model_env": "GROQ_MODEL",
        "requires_key": True,
        "local": False,
        "supports_discovery": True,
    },
    "openrouter": {
        "name": "OpenRouter",
        "kind": "openai",
        "base_url": "https://openrouter.ai/api/v1",
        "key_env": "OPENROUTER_API_KEY",
        "url_env": "OPENROUTER_BASE_URL",
        "model_env": "OPENROUTER_MODEL",
        "requires_key": True,
        "local": False,
        "supports_discovery": True,
    },
    "mistral": {
        "name": "Mistral AI",
        "kind": "openai",
        "base_url": "https://api.mistral.ai/v1",
        "key_env": "MISTRAL_API_KEY",
        "url_env": "MISTRAL_BASE_URL",
        "model_env": "MISTRAL_MODEL",
        "requires_key": True,
        "local": False,
        "supports_discovery": True,
    },
    "xai": {
        "name": "xAI",
        "kind": "openai",
        "base_url": "https://api.x.ai/v1",
        "key_env": "XAI_API_KEY",
        "url_env": "XAI_BASE_URL",
        "model_env": "XAI_MODEL",
        "requires_key": True,
        "local": False,
        "supports_discovery": True,
    },
    "together": {
        "name": "Together AI",
        "kind": "openai",
        "base_url": "https://api.together.xyz/v1",
        "key_env": "TOGETHER_API_KEY",
        "url_env": "TOGETHER_BASE_URL",
        "model_env": "TOGETHER_MODEL",
        "requires_key": True,
        "local": False,
        "supports_discovery": True,
    },
    "huggingface": {
        "name": "Hugging Face",
        "kind": "openai",
        "base_url": "https://router.huggingface.co/v1",
        "key_env": "HUGGINGFACE_API_KEY",
        "url_env": "HUGGINGFACE_BASE_URL",
        "model_env": "HUGGINGFACE_MODEL",
        "requires_key": True,
        "local": False,
        "supports_discovery": True,
    },
    "ollama": {
        "name": "Ollama (Local)",
        "kind": "openai",
        "base_url": "http://localhost:11434/v1",
        "key_env": "OLLAMA_API_KEY",
        "url_env": "OLLAMA_BASE_URL",
        "model_env": "OLLAMA_MODEL",
        "requires_key": False,
        "local": True,
        "supports_discovery": True,
    },
    "lmstudio": {
        "name": "LM Studio (Local)",
        "kind": "openai",
        "base_url": "http://localhost:1234/v1",
        "key_env": "LMSTUDIO_API_KEY",
        "url_env": "LMSTUDIO_BASE_URL",
        "model_env": "LMSTUDIO_MODEL",
        "requires_key": False,
        "local": True,
        "supports_discovery": True,
    },
    "custom": {
        "name": "Custom OpenAI-Compatible",
        "kind": "openai",
        "base_url": "",
        "key_env": "CUSTOM_API_KEY",
        "url_env": "CUSTOM_BASE_URL",
        "model_env": "CUSTOM_MODEL",
        "requires_key": False,
        "local": False,
        "supports_discovery": True,
    },
}

PROVIDER_IDS = list(PROVIDERS.keys())

_NON_CHAT_TOKENS = re.compile(
    r"(?:^|[-_/.])("
    r"embed|embedqa|embeddings|rerank|reranker|rerankqa|retriever|nemoretriever|"
    r"bge|e5|minilm|mpnet|text-embedding|"
    r"whisper|parakeet|riva|tts|asr|canary|fastpitch|hifigan|magpie|audio|voice|speech|realtime|transcribe|"
    r"flux|sdxl|stable-diffusion|diffusion|svd|wan|cosmos|trellis|dall-e|imagen|sora|veo|"
    r"kosmos|paligemma|deplot|fuyu|neva|vila|clip|siglip|yolox|grounding|dino|sam|"
    r"ocr|paddle|chart|pdf|parse|nemotron-parse|"
    r"guard|shield|moderation|omni-moderation|safety|reward|rm|pii|gliner|classifier|topic-control|"
    r"alphafold|esmfold|esm|evo|diffdock|rfdiffusion|protein|boltz|genmol|molmim|"
    r"fourcastnet|graphcast|corrdiff|pangu|openfold|vista3d|maisi|gr00t|groot|usdcode|"
    r"nvclip|video-detector|ising-calibration|synthetic-video"
    r")(?:\d+)?(?:$|[-_/.])",
    re.IGNORECASE,
)

_PREFERRED_SQL_TOKENS = re.compile(r"(coder|code|sql)", re.IGNORECASE)
_CHAT_FAMILY_TOKENS = re.compile(
    r"(instruct|chat|sonnet|opus|haiku|claude|gemini|gpt|o1|o3|o4|nemotron|deepseek|qwen|llama|mistral|mixtral|gemma|glm|kimi|phi|command|grok|minimax)",
    re.IGNORECASE,
)

_SECRET_PATTERNS = [
    re.compile(r"nvapi-[A-Za-z0-9_-]+"),
    re.compile(r"sk-ant-[A-Za-z0-9_-]+"),
    re.compile(r"sk-[A-Za-z0-9_-]{16,}"),
    re.compile(r"AIza[A-Za-z0-9_-]{20,}"),
    re.compile(r"gsk_[A-Za-z0-9_-]{16,}"),
    re.compile(r"hf_[A-Za-z0-9_-]{16,}"),
    re.compile(r"xai-[A-Za-z0-9_-]{16,}"),
    re.compile(r"Bearer\s+[A-Za-z0-9._-]+", re.IGNORECASE),
]


class ProviderError(Exception):
    """Normalized provider/API error that never leaks secrets."""

    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


def redact_secrets(text: str, extra_secret: str = "") -> str:
    """Strip known API key patterns and an explicit secret string from text."""
    cleaned = str(text or "")
    if extra_secret and extra_secret.strip():
        cleaned = cleaned.replace(extra_secret.strip(), "[REDACTED]")
    for pat in _SECRET_PATTERNS:
        cleaned = pat.sub("[REDACTED]", cleaned)
    return cleaned


def key_fingerprint(key: str) -> str:
    """Hash a key string so cache invalidation never stores an extra plaintext copy."""
    return hashlib.sha256(key.strip().encode("utf-8")).hexdigest() if key and key.strip() else ""


def _env_values() -> dict[str, str | None]:
    return dotenv_values(ENV_PATH) if ENV_PATH.exists() else {}


def get_env_value(var_name: str, default: str = "") -> str:
    return (os.environ.get(var_name) or _env_values().get(var_name) or default).strip()


def has_saved_env_value(var_name: str) -> bool:
    if not var_name:
        return False
    val = _env_values().get(var_name)
    return bool(val and val.strip())


def save_env_value(var_name: str, value: str) -> None:
    ENV_PATH.touch(exist_ok=True)
    cleaned = value.strip()
    set_key(str(ENV_PATH), var_name, cleaned, quote_mode="never")
    os.environ[var_name] = cleaned


def remove_env_value(var_name: str) -> None:
    if ENV_PATH.exists():
        unset_key(str(ENV_PATH), var_name)
    os.environ.pop(var_name, None)


def get_provider_spec(provider_id: str) -> dict:
    return PROVIDERS.get(provider_id, PROVIDERS["nvidia"])


def friendly_model_name(model_id: str) -> str:
    """Format a raw provider model ID into a concise readable label while keeping the ID intact."""
    if not model_id:
        return "Select model"
    if model_id == "Custom...":
        return "Custom..."
    short = model_id.split("/")[-1]
    short = re.sub(r"-\d{8}$", "", short)
    tokens = re.split(r"[-_]+", short)
    keep_upper = {"gpt", "sql", "ai", "glm", "r1", "v2", "v3", "v4", "it", "oss", "vl", "fp8", "bf16"}
    formatted = []
    for tok in tokens:
        if not tok:
            continue
        low = tok.lower()
        if low in keep_upper or re.fullmatch(r"\d+[bmk]", low):
            formatted.append(tok.upper())
        elif re.fullmatch(r"v\d+(?:\.\d+)?", low):
            formatted.append(low)
        else:
            formatted.append(tok.capitalize())
    label = " ".join(formatted)
    return label if len(label) <= 32 else label[:31].rstrip() + "…"


def get_active_provider_id() -> str:
    pid = get_env_value("ACTIVE_PROVIDER", "nvidia").lower()
    return pid if pid in PROVIDERS else "nvidia"


def get_provider_api_key(provider_id: str) -> str:
    spec = get_provider_spec(provider_id)
    return get_env_value(spec["key_env"], "")


def get_provider_base_url(provider_id: str) -> str:
    spec = get_provider_spec(provider_id)
    return get_env_value(spec["url_env"], spec["base_url"]).rstrip("/")


def get_provider_saved_model(provider_id: str) -> str:
    spec = get_provider_spec(provider_id)
    val = get_env_value(spec["model_env"], "")
    if not val and provider_id == "nvidia":
        val = get_env_value("NVIDIA_MODEL", "")
    return val


def save_active_selection(provider_id: str, model: str = "") -> None:
    if provider_id not in PROVIDERS:
        return
    save_env_value("ACTIVE_PROVIDER", provider_id)
    if model and model.strip():
        spec = get_provider_spec(provider_id)
        save_env_value(spec["model_env"], model.strip())
        save_env_value("ACTIVE_MODEL", model.strip())


def format_provider_error(exc: Exception, provider_id: str = "nvidia", api_key: str = "") -> str:
    """Return a clear, safe error message for auth, rate limit, timeout, model, or network failures."""
    spec = get_provider_spec(provider_id)
    pname = spec["name"]
    if isinstance(exc, ProviderError):
        return redact_secrets(str(exc), api_key)

    status_code = getattr(exc, "status_code", None)
    msg = redact_secrets(str(exc), api_key)

    if isinstance(exc, (APITimeoutError, httpx2.TimeoutException)):
        return (
            f"{pname} timed out waiting for a response. The selected model may be temporarily slow "
            "or overloaded — retry or choose another model from the top bar."
        )
    if isinstance(exc, (APIConnectionError, httpx2.ConnectError)):
        if spec["local"]:
            return (
                f"Could not connect to {pname}. Make sure the local server is running "
                f"at {get_provider_base_url(provider_id) or spec['base_url']}."
            )
        return f"Network error connecting to {pname}. Check your internet connection and base URL."

    if status_code is None and isinstance(exc, APIStatusError):
        status_code = exc.status_code
    if status_code is None:
        match = re.search(r"\b(400|401|403|404|410|429|500|502|503|504)\b", msg)
        if match:
            status_code = int(match.group(1))

    if status_code == 400:
        return (
            f"HTTP 400 (Bad Request): {pname} rejected the request parameters or model format. "
            "Verify the selected model ID and endpoint settings."
        )
    if status_code == 401:
        return f"HTTP 401 (Unauthorized): Invalid or expired {pname} API key. Check your key in Settings."
    if status_code == 403:
        return (
            f"HTTP 403 (Forbidden): Your {pname} API key does not have access to this endpoint or model. "
            "Verify account permissions or choose another model."
        )
    if status_code == 404:
        return (
            f"HTTP 404 (Not Found): The selected model or endpoint was not found on {pname}. "
            "Click Refresh Models or verify the base URL and model ID."
        )
    if status_code == 410:
        return (
            f"HTTP 410 (Gone): This model is deprecated, retired, or no longer available on {pname}. "
            "Click Refresh Models and pick an active model."
        )
    if status_code == 429:
        return f"HTTP 429 (Rate Limit): {pname} rate limit reached. Wait a moment and retry."
    if status_code == 500:
        return f"HTTP 500 (Server Error): {pname} encountered an internal error. Wait a moment and retry."
    if status_code == 502:
        return f"HTTP 502 (Bad Gateway): Temporary upstream error from {pname}. Please retry shortly."
    if status_code == 503:
        return (
            f"HTTP 503 (Service Unavailable): {pname} is temporarily overloaded or under maintenance. "
            "Retry shortly or choose another model."
        )
    if status_code == 504:
        return (
            f"HTTP 504 (Gateway Timeout): {pname} took too long to respond upstream. "
            "Retry or switch to a faster model."
        )
    return f"{pname} request failed: {msg}"


def strip_thinking(text: str) -> str:
    """Remove <think>...</think> blocks, including unclosed blocks from truncated responses."""
    cleaned = re.sub(r"<think>.*?</think>", "", text or "", flags=re.DOTALL)
    cleaned = re.sub(r"<think>.*$", "", cleaned, flags=re.DOTALL)
    return cleaned.strip()


def _extract_model_meta(obj) -> dict:
    if isinstance(obj, dict):
        return obj
    extra = getattr(obj, "model_extra", None)
    return dict(extra) if isinstance(extra, dict) else {}


def _is_chat_model(model_id: str, meta: dict) -> bool:
    if not model_id:
        return False
    if meta.get("deprecated") is True:
        return False
    if str(meta.get("status", "")).lower() in {"deprecated", "retired", "eol", "inactive", "disabled"}:
        return False
    return not _NON_CHAT_TOKENS.search(model_id)


def _rank_models(items: list[tuple[str, dict]]) -> list[str]:
    seen: set[str] = set()
    scored: list[tuple[tuple[int, str], str]] = []
    for mid, meta in items:
        if not mid or mid in seen or not _is_chat_model(mid, meta):
            continue
        seen.add(mid)
        if _PREFERRED_SQL_TOKENS.search(mid):
            rank = 0
        elif _CHAT_FAMILY_TOKENS.search(mid):
            rank = 1
        else:
            rank = 2
        scored.append(((rank, mid.lower()), mid))
    scored.sort(key=lambda x: x[0])
    return [x[1] for x in scored]


def _make_openai_client(provider_id: str, api_key: str, base_url: str, timeout: float = 35.0) -> OpenAI:
    spec = get_provider_spec(provider_id)
    effective_url = (base_url or spec["base_url"]).strip().rstrip("/")
    if not effective_url:
        raise ProviderError(f"Please configure a Base URL for {spec['name']} in Settings.")
    key = (api_key or "").strip()
    if spec["requires_key"] and not key:
        raise ProviderError(f"Please enter your {spec['name']} API key in Settings.")
    # Local OpenAI-compatible servers (Ollama/LM Studio) ignore placeholder keys when unauthenticated.
    effective_key = key or ("local-no-key" if not spec["requires_key"] else "")
    return OpenAI(base_url=effective_url, api_key=effective_key, timeout=timeout, max_retries=0)


def _list_anthropic_models(api_key: str, base_url: str) -> list[str]:
    url = (base_url or PROVIDERS["anthropic"]["base_url"]).rstrip("/") + "/v1/models"
    if not api_key.strip():
        raise ProviderError("Please enter your Anthropic API key in Settings.")
    headers = {
        "x-api-key": api_key.strip(),
        "anthropic-version": "2023-06-01",
    }
    with httpx2.Client(timeout=20.0) as client:
        resp = client.get(url, headers=headers)
    if resp.status_code >= 400:
        raise ProviderError(
            format_provider_error(
                type("E", (Exception,), {"status_code": resp.status_code})(resp.text[:300]),
                "anthropic",
                api_key,
            ),
            status_code=resp.status_code,
        )
    data = resp.json().get("data", [])
    return _rank_models([(m.get("id", ""), m) for m in data if isinstance(m, dict)])


def _list_gemini_models(api_key: str, base_url: str) -> list[str]:
    root = (base_url or PROVIDERS["gemini"]["base_url"]).rstrip("/")
    if not api_key.strip():
        raise ProviderError("Please enter your Google Gemini API key in Settings.")
    url = f"{root}/models"
    with httpx2.Client(timeout=20.0) as client:
        resp = client.get(url, headers={"x-goog-api-key": api_key.strip()})
    if resp.status_code >= 400:
        raise ProviderError(
            format_provider_error(
                type("E", (Exception,), {"status_code": resp.status_code})(resp.text[:300]),
                "gemini",
                api_key,
            ),
            status_code=resp.status_code,
        )
    items = []
    for m in resp.json().get("models", []):
        methods = m.get("supportedGenerationMethods") or []
        if "generateContent" not in methods:
            continue
        mid = str(m.get("name", "")).removeprefix("models/").strip()
        if mid:
            items.append((mid, m))
    return _rank_models(items)


def list_models(provider_id: str, api_key: str, base_url: str = "") -> list[str]:
    """Dynamically fetch chat/instruction models for the selected provider."""
    spec = get_provider_spec(provider_id)
    effective_url = (base_url or spec["base_url"]).strip().rstrip("/")
    if spec["kind"] == "anthropic":
        return _list_anthropic_models(api_key, effective_url)
    if spec["kind"] == "gemini":
        return _list_gemini_models(api_key, effective_url)

    client = _make_openai_client(provider_id, api_key, effective_url, timeout=20.0)
    response = client.models.list()
    items = []
    for m in getattr(response, "data", []) or []:
        mid = getattr(m, "id", None) or (m.get("id") if isinstance(m, dict) else None)
        if mid:
            items.append((str(mid), _extract_model_meta(m)))
    return _rank_models(items)


def _chat_openai(
    provider_id: str,
    api_key: str,
    base_url: str,
    model: str,
    messages: list[dict],
    temperature: float | None,
    max_tokens: int,
    timeout: float,
    json_mode: bool = False,
) -> tuple[str, bool, dict]:
    client = _make_openai_client(provider_id, api_key, base_url, timeout=timeout)
    kwargs: dict = {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
    }
    is_reasoning = bool(re.search(r"(?:^|/)(o1|o3|o4|gpt-5|deepseek-reasoner)", model, re.IGNORECASE))
    if temperature is not None and not is_reasoning:
        kwargs["temperature"] = temperature
    if json_mode and not is_reasoning:
        kwargs["response_format"] = {"type": "json_object"}

    try:
        resp = client.chat.completions.create(**kwargs)
    except APIStatusError as exc:
        err_low = str(exc).lower()
        retry_kwargs = dict(kwargs)
        changed = False
        if "response_format" in err_low and "response_format" in retry_kwargs:
            retry_kwargs.pop("response_format")
            changed = True
        if "max_completion_tokens" in err_low and "max_tokens" in retry_kwargs:
            retry_kwargs["max_completion_tokens"] = retry_kwargs.pop("max_tokens")
            changed = True
        if "temperature" in err_low and "temperature" in retry_kwargs:
            retry_kwargs.pop("temperature")
            changed = True
        if changed:
            resp = client.chat.completions.create(**retry_kwargs)
        else:
            raise

    choices = getattr(resp, "choices", None) or []
    usage_obj = getattr(resp, "usage", None)
    usage = {
        "prompt_tokens": int(getattr(usage_obj, "prompt_tokens", 0) or 0),
        "completion_tokens": int(getattr(usage_obj, "completion_tokens", 0) or 0),
        "total_tokens": int(getattr(usage_obj, "total_tokens", 0) or 0),
    }
    if not choices:
        return "", False, usage
    choice = choices[0]
    msg = getattr(choice, "message", None)
    content = getattr(msg, "content", None) or ""
    truncated = getattr(choice, "finish_reason", None) == "length"
    return strip_thinking(content), truncated, usage


def _chat_anthropic(
    api_key: str,
    base_url: str,
    model: str,
    messages: list[dict],
    temperature: float | None,
    max_tokens: int,
    timeout: float,
) -> tuple[str, bool, dict]:
    if not api_key.strip():
        raise ProviderError("Please enter your Anthropic API key in Settings.")
    system_parts = [m["content"] for m in messages if m.get("role") == "system" and m.get("content")]
    chat_msgs = [
        {"role": m["role"], "content": str(m["content"])}
        for m in messages
        if m.get("role") in ("user", "assistant")
    ]
    payload: dict = {
        "model": model,
        "max_tokens": max_tokens,
        "messages": chat_msgs or [{"role": "user", "content": "Hello"}],
    }
    if system_parts:
        payload["system"] = "\n\n".join(system_parts)
    if temperature is not None:
        payload["temperature"] = temperature

    url = (base_url or PROVIDERS["anthropic"]["base_url"]).rstrip("/") + "/v1/messages"
    headers = {
        "x-api-key": api_key.strip(),
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }
    with httpx2.Client(timeout=timeout) as client:
        resp = client.post(url, headers=headers, json=payload)
    if resp.status_code >= 400:
        raise ProviderError(
            format_provider_error(
                type("E", (Exception,), {"status_code": resp.status_code})(resp.text[:300]),
                "anthropic",
                api_key,
            ),
            status_code=resp.status_code,
        )
    body = resp.json()
    text_parts = [b.get("text", "") for b in body.get("content", []) if b.get("type") == "text"]
    truncated = body.get("stop_reason") == "max_tokens"
    raw_usage = body.get("usage") or {}
    pt = int(raw_usage.get("input_tokens", 0) or 0)
    ct = int(raw_usage.get("output_tokens", 0) or 0)
    usage = {"prompt_tokens": pt, "completion_tokens": ct, "total_tokens": pt + ct}
    return strip_thinking("\n".join(text_parts)), truncated, usage


def _chat_gemini(
    api_key: str,
    base_url: str,
    model: str,
    messages: list[dict],
    temperature: float | None,
    max_tokens: int,
    timeout: float,
    json_mode: bool = False,
) -> tuple[str, bool, dict]:
    if not api_key.strip():
        raise ProviderError("Please enter your Google Gemini API key in Settings.")
    system_parts = [m["content"] for m in messages if m.get("role") == "system" and m.get("content")]
    contents = []
    for m in messages:
        if m.get("role") == "user":
            contents.append({"role": "user", "parts": [{"text": str(m["content"])}]})
        elif m.get("role") == "assistant":
            contents.append({"role": "model", "parts": [{"text": str(m["content"])}]})

    gen_cfg: dict = {"maxOutputTokens": max_tokens}
    if temperature is not None:
        gen_cfg["temperature"] = temperature
    if json_mode:
        gen_cfg["responseMimeType"] = "application/json"
    payload: dict = {
        "contents": contents or [{"role": "user", "parts": [{"text": "Hello"}]}],
        "generationConfig": gen_cfg,
    }
    if system_parts:
        payload["systemInstruction"] = {"parts": [{"text": "\n\n".join(system_parts)}]}

    clean_model = model.removeprefix("models/").strip()
    root = (base_url or PROVIDERS["gemini"]["base_url"]).rstrip("/")
    url = f"{root}/models/{clean_model}:generateContent"
    headers = {"x-goog-api-key": api_key.strip(), "content-type": "application/json"}
    with httpx2.Client(timeout=timeout) as client:
        resp = client.post(url, headers=headers, json=payload)
    if resp.status_code >= 400:
        raise ProviderError(
            format_provider_error(
                type("E", (Exception,), {"status_code": resp.status_code})(resp.text[:300]),
                "gemini",
                api_key,
            ),
            status_code=resp.status_code,
        )
    body = resp.json()
    raw_usage = body.get("usageMetadata") or {}
    pt = int(raw_usage.get("promptTokenCount", 0) or 0)
    ct = int(raw_usage.get("candidatesTokenCount", 0) or 0)
    usage = {"prompt_tokens": pt, "completion_tokens": ct, "total_tokens": int(raw_usage.get("totalTokenCount", pt + ct) or 0)}
    candidates = body.get("candidates") or []
    if not candidates:
        return "", False, usage
    cand = candidates[0]
    parts = (cand.get("content") or {}).get("parts") or []
    text = "".join(p.get("text", "") for p in parts if isinstance(p, dict) and not p.get("thought"))
    truncated = cand.get("finishReason") == "MAX_TOKENS"
    return strip_thinking(text), truncated, usage


def chat_completion_with_usage(
    provider_id: str,
    api_key: str,
    base_url: str,
    model: str,
    messages: list[dict],
    temperature: float | None = 0.0,
    max_tokens: int = 2048,
    timeout: float = 35.0,
    json_mode: bool = False,
) -> tuple[str, bool, dict]:
    """Send a chat request to any supported provider; returns (text, was_truncated, usage_dict)."""
    if not model or not model.strip():
        raise ProviderError("Please select or enter a model ID in Settings.")
    spec = get_provider_spec(provider_id)
    try:
        if spec["kind"] == "anthropic":
            return _chat_anthropic(api_key, base_url, model.strip(), messages, temperature, max_tokens, timeout)
        if spec["kind"] == "gemini":
            return _chat_gemini(api_key, base_url, model.strip(), messages, temperature, max_tokens, timeout, json_mode=json_mode)
        return _chat_openai(provider_id, api_key, base_url, model.strip(), messages, temperature, max_tokens, timeout, json_mode=json_mode)
    except (ProviderError, APIError, httpx2.HTTPError) as exc:
        raise ProviderError(format_provider_error(exc, provider_id, api_key), status_code=getattr(exc, "status_code", None)) from exc


def chat_completion(
    provider_id: str,
    api_key: str,
    base_url: str,
    model: str,
    messages: list[dict],
    temperature: float | None = 0.0,
    max_tokens: int = 2048,
    timeout: float = 35.0,
) -> tuple[str, bool]:
    """Backwards-compatible wrapper returning (text, was_truncated)."""
    text, truncated, _ = chat_completion_with_usage(
        provider_id=provider_id,
        api_key=api_key,
        base_url=base_url,
        model=model,
        messages=messages,
        temperature=temperature,
        max_tokens=max_tokens,
        timeout=timeout,
    )
    return text, truncated


def test_connection(provider_id: str, api_key: str, base_url: str, model: str = "") -> tuple[bool, str]:
    """Test provider connectivity via model discovery (or a minimal chat ping if model is set)."""
    try:
        if model and model.strip():
            text, _ = chat_completion(
                provider_id=provider_id,
                api_key=api_key,
                base_url=base_url,
                model=model.strip(),
                messages=[{"role": "user", "content": "Reply with OK."}],
                temperature=0.0,
                max_tokens=128,
                timeout=25.0,
            )
            return True, f"Connected to {get_provider_spec(provider_id)['name']} ({model.strip()})." if text is not None else "Connected."
        models = list_models(provider_id, api_key, base_url)
        return True, f"Connected to {get_provider_spec(provider_id)['name']}. Found {len(models)} chat model(s)."
    except Exception as exc:
        return False, format_provider_error(exc, provider_id, api_key)
