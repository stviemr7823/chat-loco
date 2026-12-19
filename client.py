import json
import urllib.request
from config import ChatConfig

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
    api=None,                                   # an api_models.ApiModel, or None for local
    on_request: Callable[[dict], None] | None = None,
):
    headers = {"Content-Type": "application/json"}
    if api is not None:
        url = api.url
        payload = {"model": api.model, "messages": messages, "stream": True, **api.params}
        headers.update(api.headers)
        timeout = api.timeout
    else:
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
        timeout = config.timeout or None

    body = json.dumps(payload).encode("utf-8")
    if on_request is not None:
        on_request(payload)
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        resp = urllib.request.urlopen(req, timeout=timeout)
    except urllib.error.HTTPError as exc:       # APIs explain failures in the body
        detail = exc.read().decode("utf-8", "replace")[:300]
        raise RuntimeError(f"HTTP {exc.code}: {detail}") from exc

    with resp:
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
            timings = chunk.get("timings")
            if timings:
                yield "stats", _format_timings(timings)
            choices = chunk.get("choices")
            if not choices:
                continue
            delta = choices[0].get("delta", {})
            reasoning = delta.get("reasoning_content")
            if reasoning:
                yield "reasoning", reasoning
            content = delta.get("content")
            if content:
                yield "content", content


def _format_timings(t: dict) -> str:
    n = t.get("predicted_n", 0)
    secs = t.get("predicted_ms", 0) / 1000
    tps = t.get("predicted_per_second", 0)
    return f"{n} tokens  {secs:.1f}s  {tps:.1f} tokens/s"
