import json
import urllib.request
from options import ChatConfig


def fetch_models(base_url: str, timeout: float = 10.0) -> list[str]:
    url = f"{base_url.rstrip('/')}/models"
    req = urllib.request.Request(url, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    data = payload.get("data", [])
    return [item["id"] for item in data if isinstance(item, dict) and "id" in item]

# In client.py
def load_model(base_url: str, model: str, timeout: float = 120.0) -> None:
    url = f"{base_url.rstrip('/')}/v1/chat/completions"
    body = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": "hi"}],
        "max_tokens": 1,
        "stream": False,
    }).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        resp.read()

from typing import Callable

def stream_chat(
    base_url: str,
    messages: list[dict[str, str]],
    config: ChatConfig,
    model: str | None = None,
    should_stop: Callable[[], bool] | None = None,
):
    url = f"{base_url.rstrip('/')}/v1/chat/completions"
    payload = {
        "messages": messages,
        "stream": True,
        "temperature": config.temperature,
        "max_tokens": config.max_tokens,
    }
    if model:
        payload["model"] = model
    if config.thinking is not None:
        payload["chat_template_kwargs"] = {"enable_thinking": config.thinking}

    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    with urllib.request.urlopen(req, timeout=60) as resp:
        for raw_line in resp:
            if should_stop is not None and should_stop():
                return
            line = raw_line.decode("utf-8").strip()
            if not line.startswith("data: "):
                continue
            data_str = line[6:]
            if data_str == "[DONE]":
                break
            chunk = json.loads(data_str)
            delta = chunk["choices"][0].get("delta", {})
            content = delta.get("content")
            if content:
                yield content
