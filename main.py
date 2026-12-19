"""Run Chat Loco from this checkout."""

import sys

from PySide6.QtCore import QCoreApplication
from PySide6.QtWidgets import QApplication

from gui.chat_window import MainWindow


def main():
    QCoreApplication.setOrganizationName("ChatLoco")
    QCoreApplication.setApplicationName("ChatLoco")
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
