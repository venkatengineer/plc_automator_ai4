"""QSyntaxHighlighter for IEC 61131-3 Structured Text (.st)."""

from __future__ import annotations

import re

from PySide6.QtGui import QColor, QFont, QSyntaxHighlighter, QTextCharFormat, QTextDocument

from deltaforge.st.parser import ST_KEYWORDS, ST_OPERATORS, SUPPORTED_BASIC_TYPES


class STSyntaxHighlighter(QSyntaxHighlighter):
    """Syntax highlighter for DeltaForge Structured Text files."""

    _STATE_NORMAL = 0
    _STATE_COMMENT = 1

    def __init__(self, document: QTextDocument) -> None:
        super().__init__(document)

        self._kw_format = QTextCharFormat()
        self._kw_format.setForeground(QColor("#1d4ed8"))
        self._kw_format.setFontWeight(QFont.Weight.Bold)

        self._type_format = QTextCharFormat()
        self._type_format.setForeground(QColor("#0f766e"))
        self._type_format.setFontWeight(QFont.Weight.Bold)

        self._num_format = QTextCharFormat()
        self._num_format.setForeground(QColor("#b45309"))

        self._str_format = QTextCharFormat()
        self._str_format.setForeground(QColor("#15803d"))

        self._comment_format = QTextCharFormat()
        self._comment_format.setForeground(QColor("#64748b"))
        self._comment_format.setFontItalic(True)

        kw_pattern = "|".join(sorted(ST_KEYWORDS + ST_OPERATORS, key=len, reverse=True))
        type_pattern = "|".join(sorted(SUPPORTED_BASIC_TYPES, key=len, reverse=True))

        self._rules: list[tuple[re.Pattern[str], QTextCharFormat]] = [
            (re.compile(rf"\b(?:{kw_pattern})\b", re.IGNORECASE), self._kw_format),
            (re.compile(rf"\b(?:{type_pattern})\b", re.IGNORECASE), self._type_format),
            (re.compile(r"\b\d+\.\d+(?:[eE][+-]?\d+)?\b"), self._num_format),
            (re.compile(r"\b\d+(?:_\d+)*\b"), self._num_format),
            (re.compile(r"'(?:[^'\r\n]|\$')*'"), self._str_format),
            (re.compile(r"//[^\r\n]*"), self._comment_format),
        ]

    def highlightBlock(self, text: str) -> None:  # type: ignore[override]
        # Apply token rules first; comments below override earlier formatting.
        for pattern, fmt in self._rules:
            for match in pattern.finditer(text):
                self.setFormat(match.start(), match.end() - match.start(), fmt)

        # Multi-line (* ... *) comment state machine
        self.setCurrentBlockState(self._STATE_NORMAL)
        start_idx = 0
        if self.previousBlockState() != self._STATE_COMMENT:
            start_idx = text.find("(*")
            in_comment = False
        else:
            in_comment = True

        while start_idx >= 0:
            search_from = start_idx if in_comment else start_idx + 2
            end_idx = text.find("*)", search_from)
            if end_idx == -1:
                self.setCurrentBlockState(self._STATE_COMMENT)
                self.setFormat(start_idx, len(text) - start_idx, self._comment_format)
                break
            length = (end_idx + 2) - start_idx
            self.setFormat(start_idx, length, self._comment_format)
            in_comment = False
            start_idx = text.find("(*", end_idx + 2)
