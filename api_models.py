import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

PROJECT_DIR = Path(__file__).resolve().parent
MODELS_FILE = PROJECT_DIR / "models.json"
ENV_FILE = PROJECT_DIR / ".env"
SUPPORTED = ("openai", "ollama")

@dataclass
class ApiModel:
    name: str
    label: str            # shown before replies (first 10 chars)
    url: str              # full chat-completions URL
    model: str
    headers: dict = field(default_factory=dict)
    params: dict = field(default_factory=dict)   # extra body fields from the entry
    timeout: int | None = 120
    host: str = ""

def read_env(path: Path = ENV_FILE) -> dict[str, str]:
    """Minimal .env reader: KEY=value lines, # comments, optional quotes."""
    values: dict[str, str] = {}
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return values
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip().removeprefix("export ").strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        values[key] = value
    return values

def load_entries(path: Path = MODELS_FILE) -> dict[str, dict]:
    with open(path, encoding="utf-8") as f:
        return json.load(f).get("models", {})

def build(name: str, entry: dict) -> ApiModel:
    provider = entry.get("provider")
    if provider not in SUPPORTED:
        raise ValueError(f"provider {provider!r} is not supported yet")
    base = entry.get("base_url") or ("http://localhost:11434" if provider == "ollama" else "")
    if not base:
        raise ValueError("entry has no base_url")
    base = base.rstrip("/")
    if provider == "ollama":
        base += "/v1"                       # Ollama's OpenAI-compatible route
    if not entry.get("model"):
        raise ValueError("entry has no model")

    headers: dict[str, str] = {}
    key_name = entry.get("api_key_env")
    if key_name:
        parts = urlsplit(base)
        if parts.scheme != "https" and parts.hostname not in {"localhost", "127.0.0.1", "::1"}:
            raise ValueError("refusing to send an API key over plain HTTP")
        key = read_env().get(key_name) or os.environ.get(key_name, "")
        if not key:
            raise ValueError(f"{key_name} not found in .env or the environment")
        headers["Authorization"] = "Bearer " + key

    params = {k: entry[k] for k in ("temperature", "max_tokens") if k in entry}
    params.update(entry.get("options", {}))
    return ApiModel(
        name=name, label=entry.get("label", name), url=base + "/chat/completions",
        model=entry["model"], headers=headers, params=params,
        timeout=entry.get("timeout", 120) or None, host=urlsplit(base).netloc,
    )