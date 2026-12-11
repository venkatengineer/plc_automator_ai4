"""Source code editor widget with line numbers, ST highlighting, autocomplete, and errors."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Sequence

from PySide6.QtCore import QEvent, QRect, QSize, QStringListModel, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QKeyEvent,
    QPainter,
    QTextCharFormat,
    QTextCursor,
    QTextFormat,
)
from PySide6.QtWidgets import QCompleter, QPlainTextEdit, QTextEdit, QToolTip, QWidget

from deltaforge.ladder.parser import LADDER_KEYWORDS, LadderParser
from deltaforge.models.diagnostics import Diagnostic, Severity
from deltaforge.st.parser import (
    ST_KEYWORDS,
    ST_OPERATORS,
    SUPPORTED_BASIC_TYPES,
    STParser,
)
from deltaforge.ui.ladder_highlighter import LadderSyntaxHighlighter
from deltaforge.ui.st_highlighter import STSyntaxHighlighter


_IDENT_CHARS_RE = re.compile(r"[A-Za-z0-9_]")
_LOCAL_VAR_LINE_RE = re.compile(
    r"^\s*([A-Za-z_][A-Za-z0-9_]*(?:\s*,\s*[A-Za-z_][A-Za-z0-9_]*)*)\s*:",
)
_BLOCK_OPEN_RE = re.compile(
    r"^(?:PROGRAM\b|VAR\b|REPEAT\b|ELSE\b|.*\bTHEN\b|.*\bDO\b|.*\bOF\b)\s*(?:\(\*.*\*\)|//.*)?$",
    re.IGNORECASE,
)
_LADDER_OPEN_RE = re.compile(
    r"^(?:PROGRAM\b.*|NETWORK\b.*|BRANCH\s*\{)\s*(?:(?:#|//).*)?$",
    re.IGNORECASE,
)
_LADDER_OPERAND_RE = re.compile(
    r"\b(?:NO|NC|OUT|SET|RESET|TON|TOF|CTU|CTD)\s+([A-Za-z_][A-Za-z0-9_.]*)",
    re.IGNORECASE,
)


class _LineNumberArea(QWidget):
    def __init__(self, editor: CodeEditor) -> None:
        super().__init__(editor)
        self._editor = editor

    def sizeHint(self) -> QSize:
        return QSize(self._editor.line_number_area_width(), 0)

    def paintEvent(self, event) -> None:  # type: ignore[override]
        self._editor.paint_line_number_area(event)


class CodeEditor(QPlainTextEdit):
    """Monospace PLC source editor with ST syntax highlighting, autocomplete, and errors."""

    cursor_position_changed = Signal(int, int)
    diagnostics_updated = Signal(list)

    _BRACKET_PAIRS = {"(": ")", "[": "]", "{": "}"}
    _CLOSING_BRACKETS = {")": "(", "]": "[", "}": "{"}

    def __init__(
        self,
        file_path: Path | None = None,
        parent: QWidget | None = None,
        *,
        st_parser: STParser | None = None,
        ladder_parser: LadderParser | None = None,
    ) -> None:
        super().__init__(parent)
        self.file_path = file_path
        suffix = file_path.suffix.lower() if file_path else ""
        self._is_st = suffix == ".st"
        self._is_ladder = suffix == ".ldsl"
        self._st_parser = st_parser
        self._ladder_parser = ladder_parser
        self._highlighter: STSyntaxHighlighter | LadderSyntaxHighlighter | None = None
        self._project_variables: list[str] = []
        self._diagnostics: list[Diagnostic] = []
        self._diag_by_line: dict[int, list[Diagnostic]] = {}
        self._line_number_area = _LineNumberArea(self)

        font = QFont("JetBrains Mono")
        font.setStyleHint(QFont.StyleHint.Monospace)
        font.setPointSize(10)
        self.setFont(font)
        self.setTabStopDistance(self.fontMetrics().horizontalAdvance(" ") * 4)
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.setMouseTracking(True)

        self._completer = QCompleter(self)
        self._completer.setWidget(self)
        self._completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        self._completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self._completer.activated.connect(self._insert_completion)
        self._completer_model = QStringListModel(self)
        self._completer.setModel(self._completer_model)

        self._live_timer = QTimer(self)
        self._live_timer.setSingleShot(True)
        self._live_timer.setInterval(350)
        self._live_timer.timeout.connect(self._run_live_check)

        if self._is_st:
            self.enable_st_mode()
        elif self._is_ladder:
            self.enable_ladder_mode()

        self.blockCountChanged.connect(self._update_line_number_area_width)
        self.updateRequest.connect(self._update_line_number_area)
        self.cursorPositionChanged.connect(self._on_cursor_moved)
        self.textChanged.connect(self._on_text_changed)

        self._update_line_number_area_width(0)
        self._highlight_extras()

    @property
    def is_st_mode(self) -> bool:
        return self._is_st

    @property
    def is_ladder_mode(self) -> bool:
        return self._is_ladder

    @property
    def is_language_mode(self) -> bool:
        return self._is_st or self._is_ladder

    def enable_st_mode(self, project_variables: Sequence[str] = ()) -> None:
        """Enable IEC 61131-3 ST syntax highlighting, autocomplete, and live checks."""
        self._is_st = True
        self._is_ladder = False
        if not isinstance(self._highlighter, STSyntaxHighlighter):
            self._highlighter = STSyntaxHighlighter(self.document())
        if self._st_parser is None:
            self._st_parser = STParser()
        self.set_project_variables(project_variables)

    def enable_ladder_mode(self, project_variables: Sequence[str] = ()) -> None:
        """Enable Ladder DSL syntax highlighting, autocomplete, and live checks."""
        self._is_ladder = True
        self._is_st = False
        if not isinstance(self._highlighter, LadderSyntaxHighlighter):
            self._highlighter = LadderSyntaxHighlighter(self.document())
        if self._ladder_parser is None:
            self._ladder_parser = LadderParser()
        self.set_project_variables(project_variables)

    def set_project_variables(self, variables: Sequence[str]) -> None:
        """Update project-level variable names used by autocomplete."""
        self._project_variables = sorted({v for v in variables if v})
        self._refresh_completion_words()

    def completion_words(self) -> list[str]:
        """Return the current set of autocomplete words."""
        return list(self._completer_model.stringList())

    def _refresh_completion_words(self) -> None:
        words: set[str] = set()
        if self._is_st:
            words.update(ST_KEYWORDS)
            words.update(ST_OPERATORS)
            words.update(SUPPORTED_BASIC_TYPES)
            words.update(self._project_variables)
            for line in self.toPlainText().splitlines():
                match = _LOCAL_VAR_LINE_RE.match(line)
                if match:
                    for part in match.group(1).split(","):
                        ident = part.strip()
                        if ident:
                            words.add(ident)
        elif self._is_ladder:
            words.update(LADDER_KEYWORDS)
            words.update(self._project_variables)
            for match in _LADDER_OPERAND_RE.finditer(self.toPlainText()):
                words.add(match.group(1))
        self._completer_model.setStringList(sorted(words, key=str.casefold))

    def set_diagnostics(self, diagnostics: Sequence[Diagnostic]) -> None:
        """Display error/warning squiggles and gutter markers for this file."""
        self._diagnostics = list(diagnostics)
        self._diag_by_line.clear()
        for diag in self._diagnostics:
            line = diag.line or 1
            self._diag_by_line.setdefault(line, []).append(diag)
        self._highlight_extras()
        self._line_number_area.update()

    def diagnostics(self) -> list[Diagnostic]:
        return list(self._diagnostics)

    def line_number_area_width(self) -> int:
        digits = max(2, len(str(max(1, self.blockCount()))))
        marker_space = 12 if self.is_language_mode or self._diagnostics else 0
        return 12 + marker_space + self.fontMetrics().horizontalAdvance("9") * digits

    def _update_line_number_area_width(self, _new_block_count: int) -> None:
        self.setViewportMargins(self.line_number_area_width(), 0, 0, 0)

    def _update_line_number_area(self, rect: QRect, dy: int) -> None:
        if dy:
            self._line_number_area.scroll(0, dy)
        else:
            self._line_number_area.update(
                0, rect.y(), self._line_number_area.width(), rect.height()
            )
        if rect.contains(self.viewport().rect()):
            self._update_line_number_area_width(0)

    def resizeEvent(self, event) -> None:  # type: ignore[override]
        super().resizeEvent(event)
        cr = self.contentsRect()
        self._line_number_area.setGeometry(
            QRect(cr.left(), cr.top(), self.line_number_area_width(), cr.height())
        )

    def paint_line_number_area(self, event) -> None:
        painter = QPainter(self._line_number_area)
        painter.fillRect(event.rect(), QColor("#eef1f5"))
        painter.setPen(QColor("#cbd5e1"))
        painter.drawLine(
            event.rect().right(),
            event.rect().top(),
            event.rect().right(),
            event.rect().bottom(),
        )

        block = self.firstVisibleBlock()
        block_number = block.blockNumber()
        top = round(
            self.blockBoundingGeometry(block).translated(self.contentOffset()).top()
        )
        bottom = top + round(self.blockBoundingRect(block).height())
        current_line = self.textCursor().blockNumber()
        line_height = self.fontMetrics().height()

        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible() and bottom >= event.rect().top():
                line_1 = block_number + 1
                if line_1 in self._diag_by_line:
                    diags = self._diag_by_line[line_1]
                    has_err = any(d.severity == Severity.ERROR for d in diags)
                    painter.setBrush(
                        QColor("#dc2626") if has_err else QColor("#d97706")
                    )
                    painter.setPen(Qt.PenStyle.NoPen)
                    cy = top + (line_height // 2)
                    painter.drawEllipse(4, cy - 4, 8, 8)

                painter.setPen(
                    QColor("#0f172a")
                    if block_number == current_line
                    else QColor("#64748b")
                )
                painter.drawText(
                    0,
                    top,
                    self._line_number_area.width() - 6,
                    line_height,
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                    str(line_1),
                )
            block = block.next()
            top = bottom
            bottom = top + round(self.blockBoundingRect(block).height())
            block_number += 1

    def _on_text_changed(self) -> None:
        if self.is_language_mode:
            self._live_timer.start()

    def refresh_diagnostics(self) -> None:
        """Immediately parse ST or Ladder DSL buffer and update error indicators."""
        self._run_live_check()

    def refresh_st_diagnostics(self) -> None:
        """Backward-compatible alias for refresh_diagnostics."""
        self.refresh_diagnostics()

    def _run_live_check(self) -> None:
        if not self.is_language_mode:
            return
        self._refresh_completion_words()
        rel_name = self.file_path.name if self.file_path else None
        if self._is_st and self._st_parser is not None:
            result = self._st_parser.parse(self.toPlainText(), file_path=rel_name)
            self.set_diagnostics(result.diagnostics)
            self.diagnostics_updated.emit(result.diagnostics)
        elif self._is_ladder and self._ladder_parser is not None:
            ld_result = self._ladder_parser.parse(self.toPlainText(), file_path=rel_name)
            self.set_diagnostics(ld_result.diagnostics)
            self.diagnostics_updated.emit(ld_result.diagnostics)

    def _on_cursor_moved(self) -> None:
        cursor = self.textCursor()
        self.cursor_position_changed.emit(
            cursor.blockNumber() + 1, cursor.columnNumber() + 1
        )
        self._highlight_extras()
        self._line_number_area.update()

    def _highlight_extras(self) -> None:
        selections: list[QTextEdit.ExtraSelection] = []

        if not self.isReadOnly():
            line_sel = QTextEdit.ExtraSelection()
            line_sel.format.setBackground(QColor("#f1f5f9"))
            line_sel.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
            line_sel.cursor = self.textCursor()
            line_sel.cursor.clearSelection()
            selections.append(line_sel)

        doc = self.document()

        # Diagnostic squiggles & line tints
        for line_1, diags in self._diag_by_line.items():
            block = doc.findBlockByLineNumber(max(0, line_1 - 1))
            if not block.isValid():
                continue
            has_err = any(d.severity == Severity.ERROR for d in diags)
            tint_sel = QTextEdit.ExtraSelection()
            tint_sel.format.setBackground(
                QColor("#fef2f2") if has_err else QColor("#fffbeb")
            )
            tint_sel.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
            c = QTextCursor(block)
            c.clearSelection()
            tint_sel.cursor = c
            selections.append(tint_sel)

            for diag in diags:
                wave_sel = QTextEdit.ExtraSelection()
                wave_sel.format.setUnderlineStyle(
                    QTextCharFormat.UnderlineStyle.WaveUnderline
                )
                wave_sel.format.setUnderlineColor(
                    QColor("#dc2626") if diag.severity == Severity.ERROR else QColor("#d97706")
                )
                wc = QTextCursor(block)
                col_0 = max(0, (diag.column or 1) - 1)
                block_len = len(block.text())
                if block_len > 0:
                    start_pos = block.position() + min(col_0, max(0, block_len - 1))
                    wc.setPosition(start_pos)
                    wc.movePosition(
                        QTextCursor.MoveOperation.EndOfWord,
                        QTextCursor.MoveMode.KeepAnchor,
                    )
                    if wc.selectedText() == "":
                        wc.setPosition(block.position())
                        wc.movePosition(
                            QTextCursor.MoveOperation.EndOfBlock,
                            QTextCursor.MoveMode.KeepAnchor,
                        )
                    wave_sel.cursor = wc
                    selections.append(wave_sel)

        # Bracket matching
        cursor = self.textCursor()
        pos = cursor.position()
        if pos < doc.characterCount():
            ch = doc.characterAt(pos)
            match_pos = self._find_matching_bracket(pos, ch)
            if match_pos is not None:
                for p in (pos, match_pos):
                    sel = QTextEdit.ExtraSelection()
                    sel.format.setBackground(QColor("#dbeafe"))
                    sel.format.setForeground(QColor("#1d4ed8"))
                    c = self.textCursor()
                    c.setPosition(p)
                    c.movePosition(
                        QTextCursor.MoveOperation.NextCharacter,
                        QTextCursor.MoveMode.KeepAnchor,
                    )
                    sel.cursor = c
                    selections.append(sel)

        self.setExtraSelections(selections)

    def _find_matching_bracket(self, pos: int, ch: str) -> int | None:
        doc = self.document()
        total = doc.characterCount()
        if ch in self._BRACKET_PAIRS:
            target = self._BRACKET_PAIRS[ch]
            depth = 0
            for idx in range(pos, total):
                c = doc.characterAt(idx)
                if c == ch:
                    depth += 1
                elif c == target:
                    depth -= 1
                    if depth == 0:
                        return idx
        elif ch in self._CLOSING_BRACKETS:
            target = self._CLOSING_BRACKETS[ch]
            depth = 0
            for idx in range(pos, -1, -1):
                c = doc.characterAt(idx)
                if c == ch:
                    depth += 1
                elif c == target:
                    depth -= 1
                    if depth == 0:
                        return idx
        return None

    def _word_under_cursor(self) -> str:
        cursor = self.textCursor()
        cursor.select(QTextCursor.SelectionType.WordUnderCursor)
        return cursor.selectedText()

    def _insert_completion(self, completion: str) -> None:
        if self._completer.widget() is not self:
            return
        cursor = self.textCursor()
        prefix_len = len(self._completer.completionPrefix())
        cursor.movePosition(
            QTextCursor.MoveOperation.Left,
            QTextCursor.MoveMode.KeepAnchor,
            prefix_len,
        )
        cursor.insertText(completion)
        self.setTextCursor(cursor)

    def _show_completer(self, force: bool = False) -> None:
        if not self.is_language_mode:
            return
        self._refresh_completion_words()
        prefix = self._word_under_cursor()
        if not force and len(prefix) < 2:
            self._completer.popup().hide()
            return
        if prefix != self._completer.completionPrefix():
            self._completer.setCompletionPrefix(prefix)
            self._completer.popup().setCurrentIndex(
                self._completer.completionModel().index(0, 0)
            )
        if self._completer.completionCount() == 0:
            self._completer.popup().hide()
            return
        cr = self.cursorRect()
        cr.setWidth(
            self._completer.popup().sizeHintForColumn(0)
            + self._completer.popup().verticalScrollBar().sizeHint().width()
            + 16
        )
        self._completer.complete(cr)

    def viewportEvent(self, event) -> bool:  # type: ignore[override]
        if event.type() == QEvent.Type.ToolTip and self._diag_by_line:
            cursor = self.cursorForPosition(event.pos())
            line_1 = cursor.blockNumber() + 1
            diags = self._diag_by_line.get(line_1)
            if diags:
                tip = "\n".join(
                    f"[{d.severity.value.upper()} {d.code}] {d.message}"
                    for d in diags
                )
                QToolTip.showText(event.globalPos(), tip, self)
                return True
            QToolTip.hideText()
        return super().viewportEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # type: ignore[override]
        popup = self._completer.popup()
        if popup.isVisible():
            if event.key() in (
                Qt.Key.Key_Enter,
                Qt.Key.Key_Return,
                Qt.Key.Key_Tab,
                Qt.Key.Key_Backtab,
            ):
                event.ignore()
                return
            if event.key() == Qt.Key.Key_Escape:
                popup.hide()
                return

        if (
            event.key() == Qt.Key.Key_Space
            and event.modifiers() & Qt.KeyboardModifier.ControlModifier
        ):
            self._show_completer(force=True)
            return

        if event.key() == Qt.Key.Key_Tab and not event.modifiers():
            self.insertPlainText("    ")
            return

        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            cursor = self.textCursor()
            line_text = cursor.block().text()
            indent = line_text[: len(line_text) - len(line_text.lstrip(" \t"))]
            stripped = line_text.strip()
            extra = ""
            if self._is_st and _BLOCK_OPEN_RE.match(stripped):
                extra = "    "
            elif self._is_ladder and _LADDER_OPEN_RE.match(stripped):
                extra = "  "
            super().keyPressEvent(event)
            self.insertPlainText(indent + extra)
            return

        super().keyPressEvent(event)

        if self.is_language_mode:
            text = event.text()
            if text and _IDENT_CHARS_RE.match(text):
                self._show_completer(force=False)
            elif event.key() == Qt.Key.Key_Backspace:
                self._show_completer(force=False)
            elif popup.isVisible():
                popup.hide()

    def goto_line(self, line: int) -> None:
        """Move cursor to 1-based line number."""
        self.goto_location(line, 1)

    def goto_location(self, line: int, column: int = 1) -> None:
        """Move cursor to 1-based line and column."""
        block = self.document().findBlockByLineNumber(max(0, line - 1))
        if block.isValid():
            col_offset = min(max(0, column - 1), len(block.text()))
            cursor = self.textCursor()
            cursor.setPosition(block.position() + col_offset)
            self.setTextCursor(cursor)
            self.centerCursor()
            self.setFocus()
