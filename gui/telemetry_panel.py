from PySide6.QtWidgets import QWidget, QGridLayout, QLabel, QApplication
from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QFont, QFontMetrics

import telemetry
from telemetry import format_stats, sample

import sys


class TelemetryPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

        self._grid = QGridLayout(self)
        font = QFont("Arial", 10)
        font_metrics = QFontMetrics(font)
        self._grid.setColumnMinimumWidth(1, font_metrics.horizontalAdvance("00000 MHz"))
        self.setFont(font)
        self._values = {}
        telemetry.start()

        timer = QTimer(self)
        timer.timeout.connect(self.refresh)
        timer.start(1200)

        self.refresh()

    def _build_rows(self, stats):
        for row, name in enumerate(stats):
            self._grid.addWidget(QLabel(name), row, 0, alignment = Qt.AlignmentFlag.AlignLeft)
            value = QLabel()
            self._grid.addWidget(value, row, 1, alignment = Qt.AlignmentFlag.AlignRight)
            self._values[name] = value
        self._grid.setRowStretch(len(stats), 1)

    def refresh(self):
        stats = format_stats(sample())
        if not stats:
            return
        if not self._values:           # empty dict means first tick
            self._build_rows(stats)
        for name, text in stats.items():
            self._values[name].setText(text)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = TelemetryPanel()
    window.show()
    sys.exit(app.exec_())