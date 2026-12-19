"""One Java subprocess and its synchronous, bounded turn exchange."""

import os
import select
import subprocess
import time
import uuid
from collections.abc import Callable

from .protocol import MAX_LINE_BYTES, decode, encode


class GemmaProcess:
    def __init__(self, command: list[str], cwd: str | None = None,
                 timeout: float = 180.0):
        if not command or timeout <= 0:
            raise ValueError("Gemma command and positive timeout are required")
        self.timeout = timeout
        self._buffer = b""
        self._closed = False
        self._model = None
        self.proc = subprocess.Popen(command, cwd=cwd, stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, bufsize=0)
        # Java diagnostics inherit stderr. Only protocol packets may use stdout.
        try:
            hello = self._exchange({"op": "hello"}, lambda _: "")
            if hello.get("op") != "hello" or hello.get("protocol") != 2:
                raise RuntimeError(f"Unsupported Gemma handshake: {hello!r}")
        except Exception:
            self.close(force=True)
            raise

    def _send(self, packet: dict):
        if self.proc.poll() is not None:
            raise RuntimeError("Gemma process exited")
        self.proc.stdin.write(encode(packet))
        self.proc.stdin.flush()

    def _receive(self) -> dict:
        deadline = time.monotonic() + self.timeout
        while b"\n" not in self._buffer:
            remaining = deadline - time.monotonic()
            if remaining <= 0 or not select.select([self.proc.stdout], [], [], remaining)[0]:
                raise RuntimeError("Gemma process response timed out")
            chunk = os.read(self.proc.stdout.fileno(), 4096)
            if not chunk:
                raise RuntimeError("Gemma process exited before replying")
            self._buffer += chunk
            if len(self._buffer) > MAX_LINE_BYTES:
                raise RuntimeError("Gemma response exceeded 2 MB")
        raw, self._buffer = self._buffer.split(b"\n", 1)
        return decode(raw)

    def _exchange(self, request: dict, model: Callable[[list[dict]], str]) -> dict:
        self._send(request)
        while True:
            packet = self._receive()
            if packet["op"] == "model_call":
                call_id, messages = packet.get("call_id"), packet.get("messages")
                if not isinstance(call_id, int) or not isinstance(messages, list):
                    raise RuntimeError("Invalid model call from Gemma")
                if not all(isinstance(m, dict)
                           and m.get("role") in ("system", "user", "assistant")
                           and isinstance(m.get("content"), str) for m in messages):
                    raise RuntimeError("Invalid model messages from Gemma")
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

    def turn(self, text: str, model: Callable[[list[dict]], str]) -> dict:
        self._model = model
        event_id = "turn_" + uuid.uuid4().hex
        result = self._exchange({"op": "turn", "event_id": event_id, "text": text}, model)
        if (result.get("op") != "turn_result" or result.get("event_id") != event_id
                or not isinstance(result.get("reply"), str)):
            raise RuntimeError(f"Unexpected Gemma turn result: {result!r}")
        return result

    def new_session(self, model: Callable[[list[dict]], str]):
        self._model = model
        if self._exchange({"op": "new_session"}, model).get("op") != "ok":
            raise RuntimeError("Gemma did not start a new session")

    def close(self, force: bool = False):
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
