"""Professional industrial engineering stylesheet for DeltaForge IDE."""

INDUSTRIAL_QSS = """
QMainWindow, QDialog {
    background-color: #f3f5f7;
    color: #1e242b;
    font-family: "Segoe UI", "Inter", "Noto Sans", sans-serif;
    font-size: 9.5pt;
}

QMenuBar {
    background-color: #e7ebf0;
    border-bottom: 1px solid #c6cfd8;
    padding: 2px 4px;
}

QMenuBar::item {
    padding: 4px 8px;
    background: transparent;
}

QMenuBar::item:selected {
    background-color: #d0dae5;
    border-radius: 3px;
}

QToolBar {
    background-color: #edf0f4;
    border-bottom: 1px solid #c6cfd8;
    spacing: 4px;
    padding: 3px 6px;
}

QToolButton {
    background-color: #ffffff;
    border: 1px solid #c4cdd6;
    border-radius: 3px;
    padding: 4px 10px;
    color: #1e242b;
    font-weight: 500;
}

QToolButton:hover {
    background-color: #e4edf7;
    border-color: #3a75b5;
}

QToolButton:pressed {
    background-color: #d2e2f3;
}

QToolButton:disabled {
    background-color: #f0f2f5;
    color: #9aa5b1;
    border-color: #d7dde3;
}

QDockWidget {
    titlebar-close-icon: none;
    font-weight: 600;
}

QDockWidget::title {
    background-color: #e1e6ec;
    border: 1px solid #c6cfd8;
    padding: 5px 8px;
    color: #1e293b;
}

QTreeWidget, QTableWidget, QListWidget {
    background-color: #ffffff;
    border: 1px solid #c6cfd8;
    alternate-background-color: #f8fafc;
    selection-background-color: #cfe3f8;
    selection-color: #0f172a;
}

QHeaderView::section {
    background-color: #e7ebf0;
    color: #1e293b;
    padding: 4px 6px;
    border: none;
    border-right: 1px solid #c6cfd8;
    border-bottom: 1px solid #c6cfd8;
    font-weight: 600;
}

QTabWidget::pane {
    border: 1px solid #c6cfd8;
    background-color: #ffffff;
}

QTabBar::tab {
    background-color: #e5e9ee;
    border: 1px solid #c6cfd8;
    border-bottom: none;
    padding: 6px 12px;
    margin-right: 2px;
    color: #334155;
}

QTabBar::tab:selected {
    background-color: #ffffff;
    color: #0f172a;
    font-weight: 600;
    border-top: 2px solid #2563eb;
}

QStatusBar {
    background-color: #e7ebf0;
    border-top: 1px solid #c6cfd8;
    color: #334155;
}

QPushButton {
    background-color: #ffffff;
    border: 1px solid #b8c2cc;
    border-radius: 3px;
    padding: 5px 12px;
}

QPushButton:hover {
    background-color: #e4edf7;
    border-color: #3a75b5;
}

QLineEdit, QComboBox {
    background-color: #ffffff;
    border: 1px solid #b8c2cc;
    border-radius: 3px;
    padding: 4px 6px;
}
"""
