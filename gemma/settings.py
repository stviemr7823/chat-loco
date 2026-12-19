"""Configuration and a small settings dialog for the Java runner."""

import shlex
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout,
    QLineEdit, QPushButton, QSpinBox, QWidget,
)


@dataclass(frozen=True)
class GemmaSettings:
    command: tuple[str, ...]
    cwd: str | None
    timeout: int

    @classmethod
    def load(cls, settings):
        raw = settings.value("full_gemma/command", "", type=str).strip()
        if not raw:
            raise ValueError("Set the Java runner in Memory → Full Gemma Settings")
        command = tuple(shlex.split(raw))
        if not command:
            raise ValueError("Gemma command is empty")
        cwd = settings.value("full_gemma/cwd", "", type=str).strip()
        if cwd:
            cwd = str(Path(cwd).expanduser())
            if not Path(cwd).is_dir():
                raise ValueError(f"Gemma working directory does not exist: {cwd}")
        timeout = settings.value("full_gemma/timeout", 180, type=int)
        if not 5 <= timeout <= 600:
            raise ValueError("Gemma timeout must be between 5 and 600 seconds")
        return cls(command, cwd or None, timeout)


class GemmaSettingsDialog(QDialog):
    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.setWindowTitle("Full Gemma Settings")
        self.setMinimumWidth(600)
        self.command = QLineEdit(settings.value("full_gemma/command", "", type=str))
        self.command.setPlaceholderText("java -cp ... GemmaCli chat-loco --root ...")
        self.cwd = QLineEdit(settings.value("full_gemma/cwd", "", type=str))
        self.cwd.setPlaceholderText("Optional working directory")
        self.timeout = QSpinBox()
        self.timeout.setRange(5, 600)
        self.timeout.setSuffix(" seconds")
        self.timeout.setValue(settings.value("full_gemma/timeout", 180, type=int))

        form = QFormLayout(self)
        form.addRow("Java runner command:", self.command)
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        browse = QPushButton("Browse...")
        browse.clicked.connect(self._browse)
        layout.addWidget(self.cwd, 1)
        layout.addWidget(browse)
        form.addRow("Working directory:", row)
        form.addRow("Response timeout:", self.timeout)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def _browse(self):
        path = QFileDialog.getExistingDirectory(self, "Gemma working directory",
                                                 self.cwd.text())
        if path:
            self.cwd.setText(path)

    def accept(self):
        if not self.command.text().strip():
            self.command.setFocus()
            return
        self.settings.setValue("full_gemma/command", self.command.text().strip())
        self.settings.setValue("full_gemma/cwd", self.cwd.text().strip())
        self.settings.setValue("full_gemma/timeout", self.timeout.value())
        super().accept()
