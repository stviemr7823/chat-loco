
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFileDialog,
    QFormLayout, QHBoxLayout, QLineEdit, QPushButton, QWidget,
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