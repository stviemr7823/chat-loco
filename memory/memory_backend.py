import json
import subprocess
import sys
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

    def __init__(self, command: list[str], cwd: str | None = None):
        self.proc = subprocess.Popen(
            command, cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            text=True, encoding="utf-8", bufsize=1,
        )   # stderr is inherited, so Java stack traces show in your terminal
        hello = self._call({"op": "hello"})
        if hello.get("protocol") != 1:
            self.close()
            raise RuntimeError(f"Unsupported protocol: {hello.get('protocol')!r}")
        self.label = hello.get("name", "External")

    def _call(self, request: dict) -> dict:
        try:
            self.proc.stdin.write(json.dumps(request) + "\n")
            self.proc.stdin.flush()
            line = self.proc.stdout.readline()
        except OSError as exc:
            raise RuntimeError(f"Backend process unavailable: {exc}") from exc
        if not line:
            raise RuntimeError("Backend process exited")
        try:
            reply = json.loads(line)
        except ValueError:
            raise RuntimeError(f"Backend sent a non-JSON line: {line[:200]!r}")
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
        try:
            self._call({"op": "close"})
        except Exception:
            pass
        try:
            self.proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self.proc.kill()