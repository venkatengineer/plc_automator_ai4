"""Project Explorer dock widget for navigating DeltaForge workspaces."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from deltaforge.project.manager import LoadedProject


class ProjectExplorerWidget(QWidget):
    """Displays project folders, manifests, and PLC source files."""

    file_activated = Signal(Path)
    new_program_requested = Signal()
    refresh_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._project_root: Path | None = None

        header = QHBoxLayout()
        header.setContentsMargins(6, 4, 6, 4)
        self._title_label = QLabel("No project open")
        self._title_label.setStyleSheet("font-weight: 600;")

        self._new_prog_btn = QPushButton("+ Program")
        self._new_prog_btn.setEnabled(False)
        self._new_prog_btn.clicked.connect(self.new_program_requested.emit)

        self._refresh_btn = QPushButton("Refresh")
        self._refresh_btn.setEnabled(False)
        self._refresh_btn.clicked.connect(self.refresh_requested.emit)

        header.addWidget(self._title_label, 1)
        header.addWidget(self._new_prog_btn)
        header.addWidget(self._refresh_btn)

        self._tree = QTreeWidget()
        self._tree.setHeaderLabels(["Project Files", "Type"])
        self._tree.setColumnWidth(0, 185)
        self._tree.itemDoubleClicked.connect(self._on_item_double_clicked)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(header)
        layout.addWidget(self._tree)

    def set_project(self, loaded: LoadedProject | None) -> None:
        """Populate the tree from a LoadedProject or clear if None."""
        self._tree.clear()
        if loaded is None:
            self._project_root = None
            self._title_label.setText("No project open")
            self._new_prog_btn.setEnabled(False)
            self._refresh_btn.setEnabled(False)
            return

        self._project_root = loaded.root
        self._title_label.setText(loaded.config.name)
        self._new_prog_btn.setEnabled(True)
        self._refresh_btn.setEnabled(True)

        root_item = QTreeWidgetItem([loaded.config.name, "Project"])
        root_item.setExpanded(True)
        self._tree.addTopLevelItem(root_item)

        self._populate_dir(loaded.root, root_item)

    def _populate_dir(self, directory: Path, parent_item: QTreeWidgetItem) -> None:
        entries = sorted(
            directory.iterdir(),
            key=lambda p: (not p.is_dir(), p.name.lower()),
        )
        for entry in entries:
            if entry.name.startswith(".") and entry.name == ".gitkeep":
                continue
            if entry.name == "__pycache__":
                continue
            if entry.is_dir():
                dir_item = QTreeWidgetItem([entry.name + "/", "Folder"])
                parent_item.addChild(dir_item)
                if entry.name in ("programs", "variables", "hardware"):
                    dir_item.setExpanded(True)
                self._populate_dir(entry, dir_item)
            else:
                kind = self._classify_file(entry)
                file_item = QTreeWidgetItem([entry.name, kind])
                file_item.setData(0, Qt.ItemDataRole.UserRole, str(entry))
                parent_item.addChild(file_item)

    @staticmethod
    def _classify_file(path: Path) -> str:
        suffix = path.suffix.lower()
        if suffix == ".st":
            return "ST"
        if suffix == ".ldsl":
            return "Ladder DSL"
        if suffix == ".json":
            return "JSON"
        if suffix == ".md":
            return "Docs"
        return "File"

    def _on_item_double_clicked(self, item: QTreeWidgetItem, _col: int) -> None:
        raw_path = item.data(0, Qt.ItemDataRole.UserRole)
        if raw_path:
            self.file_activated.emit(Path(raw_path))
