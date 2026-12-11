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

from deltaforge.hardware.profiles import get_default_registry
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
    """Modal dialog for selecting Delta PLC family, exact CPU model, and firmware."""

    def __init__(
        self,
        current_family: str,
        current_model: str,
        current_firmware: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Configure Hardware Target")
        self.setMinimumWidth(500)
        self._registry = get_default_registry()

        self.family_combo = QComboBox()
        self.family_combo.addItems(["UNKNOWN", "DVP", "AS", "AH"])
        idx = self.family_combo.findText(current_family.upper())
        if idx >= 0:
            self.family_combo.setCurrentIndex(idx)

        self.model_combo = QComboBox()
        self.model_combo.setEditable(True)

        self.firmware_edit = QLineEdit(current_firmware)
        self.firmware_edit.setPlaceholderText("Optional firmware version (e.g. 2.8, 3.0)")

        self._status_label = QLabel("-")
        self._status_label.setWordWrap(True)
        self._evidence_label = QLabel("-")
        self._evidence_label.setWordWrap(True)
        self._evidence_label.setStyleSheet("color: #334155; font-size: 8.5pt;")

        form = QFormLayout()
        form.addRow("PLC Family:", self.family_combo)
        form.addRow("CPU Model:", self.model_combo)
        form.addRow("Firmware Version:", self.firmware_edit)
        form.addRow("Verification Status:", self._status_label)
        form.addRow("Documentation Evidence:", self._evidence_label)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(buttons)

        self.family_combo.currentTextChanged.connect(self._populate_models_for_family)
        self.model_combo.currentTextChanged.connect(self._refresh_profile_preview)

        self._populate_models_for_family(self.family_combo.currentText(), current_model)

    def _populate_models_for_family(
        self, family: str, initial_model: str | None = None
    ) -> None:
        self.model_combo.blockSignals(True)
        self.model_combo.clear()
        if family == "UNKNOWN":
            self.model_combo.addItem("UNKNOWN")
        else:
            for cpu in self._registry.list_cpu_profiles(family):
                self.model_combo.addItem(cpu.model)
            generic = self._registry.get_profile(family)
            self.model_combo.addItem(generic.model)

        target_text = (initial_model or "").strip()
        if target_text:
            found = self.model_combo.findText(target_text)
            if found >= 0:
                self.model_combo.setCurrentIndex(found)
            else:
                self.model_combo.setEditText(target_text)
        self.model_combo.blockSignals(False)
        self._refresh_profile_preview()

    def _refresh_profile_preview(self) -> None:
        family = self.family_combo.currentText()
        model = self.model_combo.currentText().strip()
        profile = self._registry.get_profile(family, model or None)
        status = profile.verification_status.value
        if profile.profile_verified:
            self._status_label.setText(f"{status} (Official manual profile)")
            self._status_label.setStyleSheet("color: #0f766e; font-weight: 600;")
        else:
            self._status_label.setText(f"{status} (Unverified / placeholder)")
            self._status_label.setStyleSheet("color: #b45309; font-weight: 600;")

        if profile.provenance:
            self._evidence_label.setText(
                "\n".join(p.format_citation() for p in profile.provenance)
            )
        else:
            self._evidence_label.setText(
                "No verified official Delta manual attached to this selection."
            )

    def values(self) -> tuple[str, str, str]:
        return (
            self.family_combo.currentText(),
            self.model_combo.currentText().strip(),
            self.firmware_edit.text().strip(),
        )
