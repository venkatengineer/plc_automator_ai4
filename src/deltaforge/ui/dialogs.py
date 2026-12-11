"""Dialogs for project creation, program creation, and hardware target selection."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from deltaforge.models.project import ProgramFormat


class NewProjectDialog(QDialog):
    """Modal dialog for creating a new DeltaForge PLC project."""

    def __init__(self, default_parent_dir: Path, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("New DeltaForge PLC Project")
        self.setMinimumWidth(460)

        self.name_edit = QLineEdit("DeltaProject")
        self.parent_dir_edit = QLineEdit(str(default_parent_dir))
        browse_btn = QPushButton("Browse...")
        browse_btn.clicked.connect(self._browse_dir)

        dir_row = QHBoxLayout()
        dir_row.addWidget(self.parent_dir_edit)
        dir_row.addWidget(browse_btn)

        self.family_combo = QComboBox()
        self.family_combo.addItems(["UNKNOWN", "DVP", "AS", "AH"])
        self.model_edit = QLineEdit()
        self.model_edit.setPlaceholderText("Optional CPU model (leave blank if unknown)")
        self.author_edit = QLineEdit()
        self.desc_edit = QLineEdit()

        form = QFormLayout()
        form.addRow("Project Name:", self.name_edit)
        form.addRow("Location:", dir_row)
        form.addRow("PLC Family:", self.family_combo)
        form.addRow("CPU Model:", self.model_edit)
        form.addRow("Author:", self.author_edit)
        form.addRow("Description:", self.desc_edit)

        note = QLabel(
            "Creates project.json, AGENTS.md, programs/, variables/, hardware/, "
            "build/, and reports/."
        )
        note.setWordWrap(True)
        note.setStyleSheet("color: #475569; font-size: 8.5pt;")

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(note)
        layout.addWidget(buttons)

    def _browse_dir(self) -> None:
        chosen = QFileDialog.getExistingDirectory(
            self, "Select Parent Directory", self.parent_dir_edit.text()
        )
        if chosen:
            self.parent_dir_edit.setText(chosen)

    def _on_accept(self) -> None:
        if not self.name_edit.text().strip():
            QMessageBox.warning(self, "Invalid Name", "Please enter a project name.")
            return
        self.accept()

    def values(self) -> dict[str, str]:
        return {
            "name": self.name_edit.text().strip(),
            "parent_dir": self.parent_dir_edit.text().strip(),
            "family": self.family_combo.currentText(),
            "model": self.model_edit.text().strip(),
            "author": self.author_edit.text().strip(),
            "description": self.desc_edit.text().strip(),
        }


class NewProgramDialog(QDialog):
    """Modal dialog for adding a new ST or Ladder DSL program to the project."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("New PLC Program")
        self.setMinimumWidth(380)

        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("e.g. ConveyorControl")
        self.format_combo = QComboBox()
        self.format_combo.addItem("Structured Text (.st)", ProgramFormat.ST.value)
        self.format_combo.addItem("Ladder Logic DSL (.ldsl)", ProgramFormat.LADDER_DSL.value)
        self.desc_edit = QLineEdit()

        form = QFormLayout()
        form.addRow("Program Name:", self.name_edit)
        form.addRow("Format:", self.format_combo)
        form.addRow("Description:", self.desc_edit)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(buttons)

    def _on_accept(self) -> None:
        if not self.name_edit.text().strip():
            QMessageBox.warning(self, "Invalid Name", "Please enter a program name.")
            return
        self.accept()

    def values(self) -> tuple[str, ProgramFormat, str]:
        return (
            self.name_edit.text().strip(),
            ProgramFormat(self.format_combo.currentData()),
            self.desc_edit.text().strip(),
        )


class HardwareTargetDialog(QDialog):
    """Modal dialog for updating the project's Delta PLC hardware family/model."""

    def __init__(
        self, current_family: str, current_model: str, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Configure Hardware Target")
        self.setMinimumWidth(420)

        self.family_combo = QComboBox()
        self.family_combo.addItems(["UNKNOWN", "DVP", "AS", "AH"])
        idx = self.family_combo.findText(current_family.upper())
        if idx >= 0:
            self.family_combo.setCurrentIndex(idx)

        self.model_edit = QLineEdit(current_model)

        form = QFormLayout()
        form.addRow("PLC Family:", self.family_combo)
        form.addRow("CPU Model:", self.model_edit)

        warning = QLabel(
            "Note: Family profiles are unverified placeholders until Milestone 5. "
            "Always confirm exact device ranges against official Delta manuals."
        )
        warning.setWordWrap(True)
        warning.setStyleSheet("color: #92400e; font-size: 8.5pt;")

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(warning)
        layout.addWidget(buttons)

    def values(self) -> tuple[str, str]:
        return self.family_combo.currentText(), self.model_edit.text().strip()
