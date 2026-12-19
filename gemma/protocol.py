"""Validated JSON lines for the local Gemma turn protocol."""

import json


MAX_LINE_BYTES = 2_000_000


def decode(raw: bytes) -> dict:
    try:
        packet = json.loads(raw)
    except (UnicodeDecodeError, ValueError) as exc:
        raise RuntimeError(f"Gemma stdout is not protocol JSON: {raw[:200]!r}") from exc
    if not isinstance(packet, dict):
        raise RuntimeError(f"Gemma response must be an object: {raw[:200]!r}")
    if not isinstance(packet.get("op"), str):
        if "protocol" in packet:
            raise RuntimeError(
                f"Gemma runner speaks protocol {packet['protocol']!r}; "
                "select the Java chat-loco runner (protocol 2)"
            )
        raise RuntimeError(f"Gemma response has no operation: {raw[:200]!r}")
    return packet


def encode(packet: dict) -> bytes:
    line = (json.dumps(packet, ensure_ascii=False) + "\n").encode("utf-8")
    if len(line) > MAX_LINE_BYTES:
        raise RuntimeError("Gemma request exceeded 2 MB")
    return line
