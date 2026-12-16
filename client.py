import json
import urllib.request


def stream_chat(base_url: str, messages: list[dict[str, str]]):
    url = f"{base_url.rstrip('/')}/v1/chat/completions"
    payload = json.dumps({"messages": messages, "stream": True}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    with urllib.request.urlopen(req, timeout=60) as resp:
        for raw_line in resp:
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
