from datetime import datetime
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent

class Logger:
    def __init__(self, log_dir: str | Path | None = None, session_id: str | None = None):
        self.log_dir = Path(log_dir) if log_dir else PROJECT_DIR / "logs"
        self.write_error = False
        self.session_id = session_id
        self.last_error = ""
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        tag = session_id or stamp
        self.path = self.log_dir / f"session_{tag}.log"
        try:
            self.log_dir.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            self.last_error = f"{self.log_dir} {repr(e)}"
            self.write_error = True
        self._file = None

    def open(self) -> "Logger":
        self._file = self.path.open("a", encoding="utf-8")
        return self

    def write(self, label: str, message: str) -> bool:
        if self.write_error:
            return False
        ts = datetime.now().astimezone().isoformat(timespec="seconds")
        try:
            if self._file is None:
                self.open()
            self._file.write(f"[{ts}] {label}:\n{message.strip()}\n\n")
            self._file.flush()
            return True
        except Exception as e:
            self.write_error = True
            self.last_error = f"{self.path} {repr(e)}"
            return False

    def close(self) -> None:
        if self._file is not None:
            try:
                self._file.close()
            except Exception as e:
                print(repr(e))
            self._file = None
