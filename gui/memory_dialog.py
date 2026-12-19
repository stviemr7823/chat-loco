
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFileDialog,
    QFormLayout, QHBoxLayout, QLineEdit, QPushButton, QSpinBox, QWidget,
)

class MemorySettingsDialog(QDialog):
    def __init__(self, repo: str, db: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Mini Gemma Settings")
        self.setMinimumWidth(500)
        self.repo_edit = QLineEdit(repo)
        self.db_edit = QLineEdit(db)

        form = QFormLayout(self)
        form.addRow("Repo folder:", self._row(self.repo_edit, self._browse_repo))
        form.addRow("Database file:", self._row(self.db_edit, self._browse_db))

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def _row(self, edit, handler):
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        button = QPushButton("Browse...")
        button.clicked.connect(handler)
        layout.addWidget(edit, 1)
        layout.addWidget(button)
        return row

    def _browse_repo(self):
        path = QFileDialog.getExistingDirectory(self, "Mini Gemma repo", self.repo_edit.text())
        if path:
            self.repo_edit.setText(path)

    def _browse_db(self):
        path, _ = QFileDialog.getSaveFileName(self, "Database file", self.db_edit.text())
        if path:
            self.db_edit.setText(path)

    def values(self) -> tuple[str, str]:
        return self.repo_edit.text().strip(), self.db_edit.text().strip()


class FullGemmaSettingsDialog(QDialog):
    def __init__(self, command: str, cwd: str, timeout: int, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Full Gemma Settings")
        self.setMinimumWidth(600)
        self.command_edit = QLineEdit(command)
        self.command_edit.setPlaceholderText("Command that runs the JSON-lines Gemma adapter")
        self.cwd_edit = QLineEdit(cwd)
        self.cwd_edit.setPlaceholderText("Optional working directory")
        self.timeout_edit = QSpinBox()
        self.timeout_edit.setRange(5, 600)
        self.timeout_edit.setSuffix(" seconds")
        self.timeout_edit.setValue(timeout)

        form = QFormLayout(self)
        form.addRow("Adapter command:", self.command_edit)
        form.addRow("Working directory:", self._cwd_row())
        form.addRow("Response timeout:", self.timeout_edit)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def _cwd_row(self):
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        button = QPushButton("Browse...")
        button.clicked.connect(self._browse_cwd)
        layout.addWidget(self.cwd_edit, 1)
        layout.addWidget(button)
        return row

    def _browse_cwd(self):
        path = QFileDialog.getExistingDirectory(self, "Gemma working directory", self.cwd_edit.text())
        if path:
            self.cwd_edit.setText(path)

    def values(self) -> tuple[str, str, int]:
        return self.command_edit.text().strip(), self.cwd_edit.text().strip(), self.timeout_edit.value()
