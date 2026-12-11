"""QSyntaxHighlighter for DeltaForge Ladder Logic DSL (.ldsl)."""

from __future__ import annotations

import re

from PySide6.QtGui import QColor, QFont, QSyntaxHighlighter, QTextCharFormat, QTextDocument


class LadderSyntaxHighlighter(QSyntaxHighlighter):
    """Syntax highlighter for DeltaForge .ldsl files."""

    def __init__(self, document: QTextDocument) -> None:
        super().__init__(document)

        self._struct_format = QTextCharFormat()
        self._struct_format.setForeground(QColor("#1d4ed8"))
        self._struct_format.setFontWeight(QFont.Weight.Bold)

        self._elem_format = QTextCharFormat()
        self._elem_format.setForeground(QColor("#0f766e"))
        self._elem_format.setFontWeight(QFont.Weight.Bold)

        self._block_format = QTextCharFormat()
        self._block_format.setForeground(QColor("#6d28d9"))
        self._block_format.setFontWeight(QFont.Weight.Bold)

        self._pipe_format = QTextCharFormat()
        self._pipe_format.setForeground(QColor("#334155"))
        self._pipe_format.setFontWeight(QFont.Weight.Bold)

        self._num_format = QTextCharFormat()
        self._num_format.setForeground(QColor("#b45309"))

        self._str_format = QTextCharFormat()
        self._str_format.setForeground(QColor("#15803d"))

        self._comment_format = QTextCharFormat()
        self._comment_format.setForeground(QColor("#64748b"))
        self._comment_format.setFontItalic(True)

        self._rules: list[tuple[re.Pattern[str], QTextCharFormat]] = [
            (
                re.compile(r"\b(?:PROGRAM|END_PROGRAM|NETWORK|BRANCH)\b", re.IGNORECASE),
                self._struct_format,
            ),
            (
                re.compile(r"\b(?:NO|NC|OUT|SET|RESET)\b", re.IGNORECASE),
                self._elem_format,
            ),
            (
                re.compile(r"\b(?:TON|TOF|CTU|CTD|PRESET|RESET_ON|INSTR)\b", re.IGNORECASE),
                self._block_format,
            ),
            (re.compile(r"[|{}]"), self._pipe_format),
            (re.compile(r"\b\d+\b"), self._num_format),
            (re.compile(r'"(?:[^"\\]|\\.)*"'), self._str_format),
            (re.compile(r"(?:#|//)[^\r\n]*"), self._comment_format),
        ]

    def highlightBlock(self, text: str) -> None:  # type: ignore[override]
        for pattern, fmt in self._rules:
            for match in pattern.finditer(text):
                self.setFormat(match.start(), match.end() - match.start(), fmt)
