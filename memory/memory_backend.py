import json
import os
import select
import subprocess
import sys
import time
from pathlib import Path


class MemoryBackend:
    """Protocol v1: ChatLoco owns the model call; the backend owns the prompt."""
    label = "None"

    def prepare(self, text: str) -> tuple[list[dict[str, str]], str]:
        """Return (messages to send to the model, evidence text to display)."""
        raise NotImplementedError

    def record_reply(self, reply: str) -> None:
        raise NotImplementedError

    def new_session(self) -> None:
        raise NotImplementedError

    def close(self) -> None:
        pass


class MiniGemmaBackend(MemoryBackend):
    label = "Mini Gemma"

    def __init__(self, repo_dir: str, db_path: str):
        repo = str(Path(repo_dir).expanduser())
        if repo not in sys.path:
            sys.path.append(repo)   # append, not insert: ChatLoco's own modules must win
        from mg05_chat import Continuity, new_session
        self._new_session = new_session
        self.chat = Continuity(db_path)
        self.session = new_session()

    def prepare(self, text):
        messages, evidence = self.chat.prompt(text, session=self.session, association_hops=1)
        self.chat.record_turn(self.session, "user", text)   # after prompt(), as mg05 does
        return messages, evidence

    def record_reply(self, reply):
        self.chat.record_turn(self.session, "assistant", reply)

    def new_session(self):
        self.session = self._new_session()

    def close(self):
        self.chat.close()


class ProcessBackend(MemoryBackend):
    """Speaks protocol v1 (JSON lines) to any subprocess, such as Full Gemma."""

    def __init__(self, command: list[str], cwd: str | None = None,
                 response_timeout: float = 60.0):
        if response_timeout <= 0:
            raise ValueError("response_timeout must be positive")
        self.response_timeout = response_timeout
        self._closed = False
        self._read_buffer = b""
        self.proc = subprocess.Popen(
            command, cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            bufsize=0,
        )   # stderr is inherited, so Java stack traces show in your terminal
        try:
            hello = self._call({"op": "hello"})
            if hello.get("protocol") != 1:
                raise RuntimeError(f"Unsupported protocol: {hello.get('protocol')!r}")
            self.label = hello.get("name", "External")
        except Exception:
            self.close()
            raise

    def _call(self, request: dict) -> dict:
        if self._closed or self.proc.poll() is not None:
            raise RuntimeError("Backend process unavailable")
        try:
            self.proc.stdin.write((json.dumps(request) + "\n").encode("utf-8"))
            self.proc.stdin.flush()
            deadline = time.monotonic() + self.response_timeout
            while b"\n" not in self._read_buffer:
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not select.select([self.proc.stdout], [], [], remaining)[0]:
                    self.close()
                    raise RuntimeError("Backend did not respond within the timeout")
                chunk = os.read(self.proc.stdout.fileno(), 4096)
                if not chunk:
                    raise RuntimeError("Backend process exited")
                self._read_buffer += chunk
                if len(self._read_buffer) > 2_000_000:
                    raise RuntimeError("Backend response exceeded 2 MB")
            raw, self._read_buffer = self._read_buffer.split(b"\n", 1)
            line = raw.decode("utf-8")
        except OSError as exc:
            raise RuntimeError(f"Backend process unavailable: {exc}") from exc
        try:
            reply = json.loads(line)
        except ValueError:
            raise RuntimeError(f"Backend sent a non-JSON line: {line[:200]!r}")
        if not isinstance(reply, dict):
            raise RuntimeError("Backend response must be a JSON object")
        if "error" in reply:
            raise RuntimeError(reply["error"])
        return reply

    def prepare(self, text):
        reply = self._call({"op": "prepare", "text": text})
        return reply["messages"], reply.get("evidence", "")

    def record_reply(self, reply):
        self._call({"op": "record_reply", "text": reply})

    def new_session(self):
        self._call({"op": "new_session"})

    def close(self):
        if self._closed:
            return
        self._closed = True
        try:
            if self.proc.poll() is None:
                try:
                    self.proc.stdin.write(b'{"op":"close"}\n')
                    self.proc.stdin.flush()
                    self.proc.wait(timeout=1)
                except (OSError, subprocess.TimeoutExpired):
                    if self.proc.poll() is None:
                        self.proc.terminate()
                    try:
                        self.proc.wait(timeout=1)
                    except subprocess.TimeoutExpired:
                        self.proc.kill()
                        self.proc.wait()
        finally:
            if self.proc.stdin:
                self.proc.stdin.close()
            if self.proc.stdout:
                self.proc.stdout.close()
