"""Electrical drafting QGraphicsItem primitives for DeltaForge Ladder Logic."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPen
from PySide6.QtWidgets import QGraphicsItem, QGraphicsRectItem, QStyleOptionGraphicsItem, QWidget

from deltaforge.models.ir import (
    CoilIR,
    CoilKind,
    ContactIR,
    ContactKind,
    CounterIR,
    InstructionIR,
    LadderElementIR,
    TimerIR,
)
from deltaforge.ui.ladder_controller import ElementPath


CELL_W = 116.0
CELL_H = 72.0
WIRE_Y = 38.0

_WIRE_PEN = QPen(QColor("#1e293b"), 2.0)
_SYMBOL_PEN = QPen(QColor("#0f172a"), 2.2)
_SELECT_PEN = QPen(QColor("#2563eb"), 2.0, Qt.PenStyle.DashLine)
_BOX_PEN = QPen(QColor("#334155"), 1.8)
_UNVERIFIED_PEN = QPen(QColor("#b45309"), 1.2)
_BOX_BRUSH = QBrush(QColor("#f8fafc"))
_LABEL_FONT = QFont("JetBrains Mono", 8)
_BADGE_FONT = QFont("JetBrains Mono", 7)


class LadderElementItem(QGraphicsRectItem):
    """Selectable electrical drafting symbol representing one LadderElementIR."""

    def __init__(
        self,
        element: LadderElementIR,
        path: ElementPath,
        width: float = CELL_W,
        height: float = CELL_H,
    ) -> None:
        super().__init__(0.0, 0.0, width, height)
        self.element = element
        self.element_path = path
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setPen(QPen(Qt.PenStyle.NoPen))
        self.setBrush(QBrush(Qt.BrushStyle.NoBrush))

    def paint(
        self,
        painter,
        option: QStyleOptionGraphicsItem,
        widget: QWidget | None = None,
    ) -> None:
        rect = self.rect()
        w = rect.width()
        mid_x = w / 2.0
        y = WIRE_Y

        if self.isSelected():
            painter.save()
            painter.fillRect(rect.adjusted(2, 2, -2, -2), QColor("#eff6ff"))
            painter.setPen(_SELECT_PEN)
            painter.drawRect(rect.adjusted(2, 2, -2, -2))
            painter.restore()

        elem = self.element
        if isinstance(elem, ContactIR):
            self._paint_contact(painter, elem, w, mid_x, y)
        elif isinstance(elem, CoilIR):
            self._paint_coil(painter, elem, w, mid_x, y)
        elif isinstance(elem, TimerIR):
            self._paint_block(
                painter,
                title=elem.timer_type,
                line1=elem.device,
                line2=f"PT:{elem.preset}",
                w=w,
                y=y,
                unverified=True,
            )
        elif isinstance(elem, CounterIR):
            line2 = f"PV:{elem.preset}"
            if elem.reset_operand:
                line2 += f" R:{elem.reset_operand}"
            self._paint_block(
                painter,
                title=elem.counter_type,
                line1=elem.device,
                line2=line2,
                w=w,
                y=y,
                unverified=True,
            )
        elif isinstance(elem, InstructionIR):
            ops = " ".join(elem.operands)
            self._paint_block(
                painter,
                title=elem.mnemonic,
                line1=ops or "-",
                line2="INSTR",
                w=w,
                y=y,
                unverified=True,
            )

    @staticmethod
    def _paint_contact(
        painter, elem: ContactIR, w: float, mid_x: float, y: float
    ) -> None:
        gap = 8.0
        bar_h = 12.0
        painter.setPen(_WIRE_PEN)
        painter.drawLine(0, int(y), int(mid_x - gap), int(y))
        painter.drawLine(int(mid_x + gap), int(y), int(w), int(y))

        painter.setPen(_SYMBOL_PEN)
        painter.drawLine(
            int(mid_x - gap), int(y - bar_h), int(mid_x - gap), int(y + bar_h)
        )
        painter.drawLine(
            int(mid_x + gap), int(y - bar_h), int(mid_x + gap), int(y + bar_h)
        )
        if elem.kind == ContactKind.NC:
            painter.drawLine(
                int(mid_x - gap + 2),
                int(y + bar_h - 2),
                int(mid_x + gap - 2),
                int(y - bar_h + 2),
            )

        painter.setFont(_LABEL_FONT)
        painter.drawText(
            QRectF(4, 4, w - 8, 18),
            Qt.AlignmentFlag.AlignCenter,
            elem.operand,
        )

    @staticmethod
    def _paint_coil(
        painter, elem: CoilIR, w: float, mid_x: float, y: float
    ) -> None:
        r = 12.0
        painter.setPen(_WIRE_PEN)
        painter.drawLine(0, int(y), int(mid_x - r), int(y))
        painter.drawLine(int(mid_x + r), int(y), int(w), int(y))

        painter.setPen(_SYMBOL_PEN)
        # Left arc '(' and right arc ')'
        arc_rect = QRectF(mid_x - r, y - r, r * 2, r * 2)
        painter.drawArc(arc_rect, 115 * 16, 130 * 16)
        painter.drawArc(arc_rect, -65 * 16, 130 * 16)

        marker = ""
        if elem.kind == CoilKind.SET:
            marker = "S"
        elif elem.kind == CoilKind.RESET:
            marker = "R"
        if marker:
            painter.setFont(_LABEL_FONT)
            painter.drawText(
                QRectF(mid_x - r, y - r, r * 2, r * 2),
                Qt.AlignmentFlag.AlignCenter,
                marker,
            )

        painter.setFont(_LABEL_FONT)
        painter.drawText(
            QRectF(4, 4, w - 8, 18),
            Qt.AlignmentFlag.AlignCenter,
            elem.operand,
        )

    @staticmethod
    def _paint_block(
        painter,
        *,
        title: str,
        line1: str,
        line2: str,
        w: float,
        y: float,
        unverified: bool = False,
    ) -> None:
        margin_x = 12.0
        box = QRectF(margin_x, 12.0, w - 2 * margin_x, CELL_H - 18.0)

        painter.setPen(_WIRE_PEN)
        painter.drawLine(0, int(y), int(box.left()), int(y))
        painter.drawLine(int(box.right()), int(y), int(w), int(y))

        painter.setBrush(_BOX_BRUSH)
        painter.setPen(_UNVERIFIED_PEN if unverified else _BOX_PEN)
        painter.drawRect(box)

        painter.setPen(QColor("#0f172a"))
        header_font = QFont(_LABEL_FONT)
        header_font.setBold(True)
        painter.setFont(header_font)
        painter.drawText(
            QRectF(box.left() + 4, box.top() + 3, box.width() - 8, 16),
            Qt.AlignmentFlag.AlignCenter,
            title,
        )
        painter.setFont(_BADGE_FONT)
        painter.drawText(
            QRectF(box.left() + 4, box.top() + 20, box.width() - 8, 14),
            Qt.AlignmentFlag.AlignCenter,
            line1,
        )
        painter.setPen(QColor("#92400e") if unverified else QColor("#475569"))
        painter.drawText(
            QRectF(box.left() + 4, box.top() + 35, box.width() - 8, 14),
            Qt.AlignmentFlag.AlignCenter,
            line2,
        )


class NetworkHeaderItem(QGraphicsRectItem):
    """Selectable header bar for a Ladder network (index and label)."""

    def __init__(
        self,
        net_pos: int,
        net_index: int,
        label: str,
        width: float,
    ) -> None:
        super().__init__(0.0, 0.0, width, 24.0)
        self.net_pos = net_pos
        self.net_index = net_index
        self.label = label
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setPen(QPen(QColor("#cbd5e1"), 1.0))
        self.setBrush(QBrush(QColor("#e2e8f0")))

    def paint(
        self,
        painter,
        option: QStyleOptionGraphicsItem,
        widget: QWidget | None = None,
    ) -> None:
        if self.isSelected():
            painter.setBrush(QBrush(QColor("#dbeafe")))
            painter.setPen(QPen(QColor("#2563eb"), 1.5))
        else:
            painter.setBrush(self.brush())
            painter.setPen(self.pen())
        painter.drawRect(self.rect())

        painter.setPen(QColor("#0f172a"))
        font = QFont(_LABEL_FONT)
        font.setBold(True)
        painter.setFont(font)
        text = f"NETWORK {self.net_index}" + (f" — {self.label}" if self.label else "")
        painter.drawText(
            self.rect().adjusted(8, 0, -8, 0),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
            text,
        )
