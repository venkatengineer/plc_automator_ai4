"""Bottom Diagnostics and Build Output dock panel."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QPlainTextEdit,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from deltaforge.models.diagnostics import DiagnosticReport, Severity


class DiagnosticsPanel(QWidget):
    """Displays structured diagnostics and build/export output logs."""

    diagnostic_activated = Signal(str, int, int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._tabs = QTabWidget()

        self._table = QTableWidget(0, 6)
        self._table.setHorizontalHeaderLabels(
            ["Severity", "Code", "Category", "File", "Line", "Message"]
        )
        self._table.setColumnWidth(0, 80)
        self._table.setColumnWidth(1, 100)
        self._table.setColumnWidth(2, 95)
        self._table.setColumnWidth(3, 180)
        self._table.setColumnWidth(4, 55)
        self._table.horizontalHeader().setStretchLastSection(True)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.cellDoubleClicked.connect(self._on_row_double_clicked)

        self._output = QPlainTextEdit()
        self._output.setReadOnly(True)
        mono = QFont("JetBrains Mono")
        mono.setStyleHint(QFont.StyleHint.Monospace)
        mono.setPointSize(9)
        self._output.setFont(mono)

        self._tabs.addTab(self._table, "Diagnostics (0)")
        self._tabs.addTab(self._output, "Build Output")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._tabs)

    def set_report(self, report: DiagnosticReport) -> None:
        self._table.setRowCount(len(report.diagnostics))
        for row, diag in enumerate(report.diagnostics):
            sev_item = QTableWidgetItem(diag.severity.value.upper())
            if diag.severity == Severity.ERROR:
                sev_item.setForeground(QColor("#b91c1c"))
            elif diag.severity == Severity.WARNING:
                sev_item.setForeground(QColor("#b45309"))
            else:
                sev_item.setForeground(QColor("#1d4ed8"))

            file_str = diag.file or ""
            line_num = diag.line or 0
            col_num = diag.column or 1

            sev_item.setData(Qt.ItemDataRole.UserRole, (file_str, line_num, col_num))

            msg_item = QTableWidgetItem(diag.message)
            if diag.evidence:
                msg_item.setToolTip(f"Evidence: {diag.evidence}")

            self._table.setItem(row, 0, sev_item)
            self._table.setItem(row, 1, QTableWidgetItem(diag.code))
            self._table.setItem(row, 2, QTableWidgetItem(diag.category.value))
            self._table.setItem(row, 3, QTableWidgetItem(file_str))
            self._table.setItem(
                row, 4, QTableWidgetItem(str(diag.line) if diag.line else "-")
            )
            self._table.setItem(row, 5, msg_item)

        self._tabs.setTabText(
            0,
            f"Diagnostics ({report.error_count}E / {report.warning_count}W / {report.info_count}I)",
        )
        self._tabs.setCurrentIndex(0)

    def append_output(self, text: str) -> None:
        self._output.appendPlainText(text)

    def show_output_tab(self) -> None:
        self._tabs.setCurrentIndex(1)

    def clear_all(self) -> None:
        self._table.setRowCount(0)
        self._tabs.setTabText(0, "Diagnostics (0)")
        self._output.clear()

    def _on_row_double_clicked(self, row: int, _col: int) -> None:
        item = self._table.item(row, 0)
        if item is None:
            return
        data = item.data(Qt.ItemDataRole.UserRole)
        if data and data[0]:
            self.diagnostic_activated.emit(data[0], int(data[1]), int(data[2]))
