"""A turn-oriented bridge to Gemma's Java chat-loco command."""

import json
import os
import select
import subprocess
import time
import uuid
from collections.abc import Callable


class GemmaBackend:
    def __init__(self, command: list[str], timeout: float = 180.0,
                 cwd: str | None = None):
        self.timeout = timeout
        self._buffer = b""
        self._closed = False
        self._model = None
        self.proc = subprocess.Popen(command, cwd=cwd, stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, bufsize=0)
        # Gemma diagnostics inherit stderr.
        try:
            hello = self._exchange({"op": "hello"}, lambda _: "")
            if hello.get("op") != "hello" or hello.get("protocol") != 2:
                raise RuntimeError("Unsupported Gemma bridge protocol")
        except Exception:
            self.close(force=True)
            raise

    def _send(self, packet: dict) -> None:
        if self.proc.poll() is not None:
            raise RuntimeError("Gemma process exited")
        self.proc.stdin.write((json.dumps(packet) + "\n").encode("utf-8"))
        self.proc.stdin.flush()

    def _receive(self) -> dict:
        deadline = time.monotonic() + self.timeout
        while b"\n" not in self._buffer:
            remaining = deadline - time.monotonic()
            if remaining <= 0 or not select.select([self.proc.stdout], [], [], remaining)[0]:
                raise RuntimeError("Gemma process response timed out")
            chunk = os.read(self.proc.stdout.fileno(), 4096)
            if not chunk:
                raise RuntimeError("Gemma process exited")
            self._buffer += chunk
            if len(self._buffer) > 2_000_000:
                raise RuntimeError("Gemma response exceeded 2 MB")
        raw, self._buffer = self._buffer.split(b"\n", 1)
        try:
            packet = json.loads(raw)
        except (UnicodeDecodeError, ValueError) as exc:
            raise RuntimeError(f"Gemma stdout was not protocol JSON: {raw[:200]!r}") from exc
        if not isinstance(packet, dict):
            raise RuntimeError(f"Gemma response must be an object: {raw[:200]!r}")
        if "op" not in packet:
            if "protocol" in packet:
                raise RuntimeError(
                    f"Gemma runner uses protocol {packet['protocol']!r}; "
                    "Full Gemma requires the Java 'chat-loco' runner (protocol 2)"
                )
            raise RuntimeError(f"Gemma response has no operation: {raw[:200]!r}")
        return packet

    def _exchange(self, request: dict, model: Callable[[list[dict]], str]) -> dict:
        self._send(request)
        while True:
            packet = self._receive()
            if packet["op"] == "model_call":
                call_id = packet.get("call_id")
                messages = packet.get("messages")
                if not isinstance(call_id, int) or not isinstance(messages, list):
                    raise RuntimeError("Invalid model request from Gemma")
                try:
                    reply = model(messages)
                    if not isinstance(reply, str) or not reply.strip():
                        raise ValueError("Model returned no text")
                    self._send({"op": "model_result", "call_id": call_id, "text": reply})
                except Exception as exc:
                    self._send({"op": "model_result", "call_id": call_id, "error": str(exc)})
            elif packet["op"] == "error":
                raise RuntimeError(str(packet.get("message", "Gemma error")))
            else:
                return packet

    def turn(self, text: str, model: Callable[[list[dict]], str],
             event_id: str | None = None) -> dict:
        self._model = model
        event_id = event_id or "turn_" + uuid.uuid4().hex
        result = self._exchange({"op": "turn", "event_id": event_id, "text": text}, model)
        if result.get("op") != "turn_result" or result.get("event_id") != event_id:
            raise RuntimeError("Unexpected Gemma turn result")
        return result

    def new_session(self, model: Callable[[list[dict]], str]) -> None:
        self._model = model
        if self._exchange({"op": "new_session"}, model).get("op") != "ok":
            raise RuntimeError("Gemma did not start a new session")

    def close(self, force: bool = False) -> None:
        if self._closed:
            return
        self._closed = True
        if self.proc.poll() is None:
            if not force:
                try:
                    self._exchange({"op": "close"}, self._model or (lambda _: ""))
                    self.proc.wait(timeout=2)
                except Exception:
                    pass
            if self.proc.poll() is None:
                self.proc.terminate()
                try:
                    self.proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    self.proc.kill()
                    self.proc.wait()
        self.proc.stdin.close()
        self.proc.stdout.close()
