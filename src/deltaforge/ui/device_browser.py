"""Right-hand Properties and Device Browser dock widget."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from deltaforge.project.manager import LoadedProject


class PropertiesDeviceBrowser(QWidget):
    """Displays project metadata, hardware profile details, and project devices."""

    change_target_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._tabs = QTabWidget()

        # Tab 1: Properties & Hardware Target
        props_page = QWidget()
        props_layout = QVBoxLayout(props_page)

        proj_box = QGroupBox("Project")
        proj_form = QFormLayout(proj_box)
        self._proj_name = QLabel("-")
        self._proj_root = QLabel("-")
        self._proj_root.setWordWrap(True)
        self._proj_progs = QLabel("-")
        proj_form.addRow("Name:", self._proj_name)
        proj_form.addRow("Location:", self._proj_root)
        proj_form.addRow("Programs:", self._proj_progs)

        hw_box = QGroupBox("Delta Hardware Target")
        hw_form = QFormLayout(hw_box)
        self._hw_family = QLabel("-")
        self._hw_model = QLabel("-")
        self._hw_ispsoft = QLabel("-")
        self._hw_verified = QLabel("-")
        self._hw_notes = QLabel("-")
        self._hw_notes.setWordWrap(True)
        hw_form.addRow("Family:", self._hw_family)
        hw_form.addRow("Model:", self._hw_model)
        hw_form.addRow("ISPSoft Ref:", self._hw_ispsoft)
        hw_form.addRow("Verified:", self._hw_verified)
        hw_form.addRow("Notes:", self._hw_notes)

        btn_row = QHBoxLayout()
        self._target_btn = QPushButton("Configure Target...")
        self._target_btn.setEnabled(False)
        self._target_btn.clicked.connect(self.change_target_requested.emit)
        btn_row.addStretch(1)
        btn_row.addWidget(self._target_btn)

        props_layout.addWidget(proj_box)
        props_layout.addWidget(hw_box)
        props_layout.addLayout(btn_row)
        props_layout.addStretch(1)

        # Tab 2: Device Browser (Project Variables + Profile Device Classes)
        dev_page = QWidget()
        dev_layout = QVBoxLayout(dev_page)

        dev_layout.addWidget(QLabel("Declared Variables / Devices (variables/symbols.json):"))
        self._var_table = QTableWidget(0, 4)
        self._var_table.setHorizontalHeaderLabels(["Name", "Type", "Device", "Scope"])
        self._var_table.horizontalHeader().setStretchLastSection(True)
        self._var_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        dev_layout.addWidget(self._var_table)

        dev_layout.addWidget(QLabel("Target Device Classes (Profile Spec):"))
        self._class_table = QTableWidget(0, 4)
        self._class_table.setHorizontalHeaderLabels(["Prefix", "Name", "Range", "Verified"])
        self._class_table.horizontalHeader().setStretchLastSection(True)
        self._class_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        dev_layout.addWidget(self._class_table)

        self._tabs.addTab(props_page, "Properties")
        self._tabs.addTab(dev_page, "Device Browser")

        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.addWidget(self._tabs)

    def set_project(self, loaded: LoadedProject | None) -> None:
        if loaded is None:
            self._proj_name.setText("-")
            self._proj_root.setText("-")
            self._proj_progs.setText("-")
            self._hw_family.setText("-")
            self._hw_model.setText("-")
            self._hw_ispsoft.setText("-")
            self._hw_verified.setText("-")
            self._hw_notes.setText("Open or create a project to inspect hardware details.")
            self._target_btn.setEnabled(False)
            self._var_table.setRowCount(0)
            self._class_table.setRowCount(0)
            return

        cfg = loaded.config
        prof = loaded.hardware_profile
        self._proj_name.setText(cfg.name)
        self._proj_root.setText(str(loaded.root))
        self._proj_progs.setText(str(len(cfg.programs)))
        self._hw_family.setText(cfg.hardware.family)
        self._hw_model.setText(cfg.hardware.model)
        self._hw_ispsoft.setText(cfg.hardware.ispsoft_version)
        self._hw_verified.setText("Yes" if prof.profile_verified else "No (Unverified)")
        self._hw_notes.setText(cfg.hardware.notes or prof.description)
        self._target_btn.setEnabled(True)

        self._var_table.setRowCount(len(loaded.variables))
        for row, var in enumerate(loaded.variables):
            self._var_table.setItem(row, 0, QTableWidgetItem(var.name))
            self._var_table.setItem(row, 1, QTableWidgetItem(var.data_type))
            self._var_table.setItem(row, 2, QTableWidgetItem(var.device or "-"))
            self._var_table.setItem(row, 3, QTableWidgetItem(var.scope))

        self._class_table.setRowCount(len(prof.device_classes))
        for row, dc in enumerate(prof.device_classes):
            rng = (
                f"{dc.range_min}..{dc.range_max}"
                if dc.range_min is not None and dc.range_max is not None
                else "Unverified"
            )
            self._class_table.setItem(row, 0, QTableWidgetItem(dc.prefix))
            self._class_table.setItem(row, 1, QTableWidgetItem(dc.name))
            self._class_table.setItem(row, 2, QTableWidgetItem(rng))
            self._class_table.setItem(
                row, 3, QTableWidgetItem("Yes" if dc.verified else "No")
            )
