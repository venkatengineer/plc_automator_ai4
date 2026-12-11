"""QGraphicsView / QGraphicsScene canvas for graphical Ladder Logic."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QBrush, QColor, QPainter, QPen
from PySide6.QtWidgets import QGraphicsLineItem, QGraphicsScene, QGraphicsView, QWidget

from deltaforge.models.ir import BranchIR, LadderElementIR, ProgramIR
from deltaforge.ui.ladder_controller import ElementPath
from deltaforge.ui.ladder_items import (
    CELL_H,
    CELL_W,
    WIRE_Y,
    LadderElementItem,
    NetworkHeaderItem,
)


RAIL_MARGIN_X = 36.0
INNER_PAD_X = 20.0
BRANCH_PAD_X = 18.0
BRANCH_GAP_Y = 8.0
NETWORK_GAP_Y = 20.0
MIN_CANVAS_W = 720.0

_RAIL_PEN = QPen(QColor("#0f172a"), 3.0)
_WIRE_PEN = QPen(QColor("#1e293b"), 2.0)


class LadderCanvasView(QGraphicsView):
    """Graphical Ladder Logic canvas rendering rails, networks, and nested branches."""

    selection_changed = Signal(object)  # ElementPath | None

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._scene = QGraphicsScene(self)
        self._scene.setBackgroundBrush(QBrush(QColor("#ffffff")))
        self._scene.selectionChanged.connect(self._on_scene_selection_changed)
        self.setScene(self._scene)
        self.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self._item_by_path: dict[ElementPath, LadderElementItem | NetworkHeaderItem] = {}
        self._suppress_selection = False
        self._selected_path: ElementPath | None = None

    @property
    def selected_path(self) -> ElementPath | None:
        return self._selected_path

    def render_program(
        self, program: ProgramIR, *, preserve_selection: ElementPath | None = None
    ) -> None:
        """Rebuild the scene from a Ladder ProgramIR."""
        target_sel = preserve_selection if preserve_selection is not None else self._selected_path
        self._suppress_selection = True
        try:
            self._scene.clear()
            self._item_by_path.clear()

            # Compute overall canvas width across all networks
            net_sizes = [self._measure_sequence(net.elements) for net in program.networks]
            max_seq_w = max((w for w, _ in net_sizes), default=0.0)
            right_rail_x = max(
                MIN_CANVAS_W - RAIL_MARGIN_X,
                RAIL_MARGIN_X + INNER_PAD_X * 2 + max_seq_w,
            )
            scene_w = right_rail_x + RAIL_MARGIN_X

            y = 16.0
            for net_pos, net in enumerate(program.networks):
                seq_w, seq_h = net_sizes[net_pos]
                rung_h = max(CELL_H, seq_h)

                header = NetworkHeaderItem(
                    net_pos=net_pos,
                    net_index=net.index,
                    label=net.label,
                    width=scene_w - 2 * 16.0,
                )
                header.setPos(16.0, y)
                self._scene.addItem(header)
                self._item_by_path[(net_pos,)] = header

                body_y = y + 28.0
                bus_y = body_y + WIRE_Y

                # Left & right power rail segments for this network
                self._add_line(
                    RAIL_MARGIN_X, body_y, RAIL_MARGIN_X, body_y + rung_h, _RAIL_PEN
                )
                self._add_line(
                    right_rail_x, body_y, right_rail_x, body_y + rung_h, _RAIL_PEN
                )

                # Lead-in wire from left rail
                start_x = RAIL_MARGIN_X + INNER_PAD_X
                self._add_line(RAIL_MARGIN_X, bus_y, start_x, bus_y, _WIRE_PEN)

                end_x = self._render_sequence(
                    net.elements,
                    x=start_x,
                    y=body_y,
                    path_prefix=(net_pos,),
                )

                # Lead-out wire to right rail
                self._add_line(end_x, bus_y, right_rail_x, bus_y, _WIRE_PEN)

                y = body_y + rung_h + NETWORK_GAP_Y

            total_h = max(320.0, y + 16.0)
            self._scene.setSceneRect(0.0, 0.0, scene_w, total_h)

            if target_sel is not None and target_sel in self._item_by_path:
                self._item_by_path[target_sel].setSelected(True)
                self._selected_path = target_sel
            else:
                self._selected_path = None
        finally:
            self._suppress_selection = False

        self.selection_changed.emit(self._selected_path)

    def select_path(self, path: ElementPath | None) -> None:
        """Programmatically select a node/network on the canvas."""
        self._suppress_selection = True
        try:
            self._scene.clearSelection()
            if path is not None and path in self._item_by_path:
                self._item_by_path[path].setSelected(True)
                self._selected_path = path
            else:
                self._selected_path = None
        finally:
            self._suppress_selection = False
        self.selection_changed.emit(self._selected_path)

    def _on_scene_selection_changed(self) -> None:
        if self._suppress_selection:
            return
        selected = self._scene.selectedItems()
        path: ElementPath | None = None
        if selected:
            item = selected[0]
            if isinstance(item, LadderElementItem):
                path = item.element_path
            elif isinstance(item, NetworkHeaderItem):
                path = (item.net_pos,)
        self._selected_path = path
        self.selection_changed.emit(path)

    def _add_line(
        self, x1: float, y1: float, x2: float, y2: float, pen: QPen
    ) -> QGraphicsLineItem:
        line = QGraphicsLineItem(x1, y1, x2, y2)
        line.setPen(pen)
        self._scene.addItem(line)
        return line

    @classmethod
    def _measure_element(cls, elem: LadderElementIR) -> tuple[float, float]:
        if isinstance(elem, BranchIR):
            if not elem.paths:
                return CELL_W, CELL_H
            leg_sizes = [cls._measure_sequence(leg) for leg in elem.paths]
            max_w = max(w for w, _ in leg_sizes)
            total_h = sum(h for _, h in leg_sizes) + BRANCH_GAP_Y * (len(leg_sizes) - 1)
            return max_w + 2 * BRANCH_PAD_X, max(CELL_H, total_h)
        return CELL_W, CELL_H

    @classmethod
    def _measure_sequence(cls, seq: list[LadderElementIR]) -> tuple[float, float]:
        if not seq:
            return 0.0, CELL_H
        sizes = [cls._measure_element(e) for e in seq]
        return sum(w for w, _ in sizes), max(h for _, h in sizes)

    def _render_sequence(
        self,
        seq: list[LadderElementIR],
        *,
        x: float,
        y: float,
        path_prefix: ElementPath,
    ) -> float:
        cur_x = x
        for idx, elem in enumerate(seq):
            elem_path = path_prefix + (idx,)
            if isinstance(elem, BranchIR):
                cur_x = self._render_branch(elem, x=cur_x, y=y, path=elem_path)
            else:
                item = LadderElementItem(elem, elem_path, CELL_W, CELL_H)
                item.setPos(cur_x, y)
                self._scene.addItem(item)
                self._item_by_path[elem_path] = item
                cur_x += CELL_W
        return cur_x

    def _render_branch(
        self,
        branch: BranchIR,
        *,
        x: float,
        y: float,
        path: ElementPath,
    ) -> float:
        branch_w, _ = self._measure_element(branch)
        split_x = x + BRANCH_PAD_X * 0.5
        merge_x = x + branch_w - BRANCH_PAD_X * 0.5
        leg_start_x = x + BRANCH_PAD_X

        # Horizontal entry from parent wire to split bar at y + WIRE_Y
        self._add_line(x, y + WIRE_Y, split_x, y + WIRE_Y, _WIRE_PEN)

        leg_bus_ys: list[float] = []
        cur_y = y
        for leg_idx, leg in enumerate(branch.paths):
            _, leg_h = self._measure_sequence(leg)
            leg_bus_y = cur_y + WIRE_Y
            leg_bus_ys.append(leg_bus_y)

            self._add_line(split_x, leg_bus_y, leg_start_x, leg_bus_y, _WIRE_PEN)
            end_x = self._render_sequence(
                leg,
                x=leg_start_x,
                y=cur_y,
                path_prefix=path + (leg_idx,),
            )
            self._add_line(end_x, leg_bus_y, merge_x, leg_bus_y, _WIRE_PEN)
            cur_y += leg_h + BRANCH_GAP_Y

        if leg_bus_ys:
            top_y, bot_y = leg_bus_ys[0], leg_bus_ys[-1]
            self._add_line(split_x, top_y, split_x, bot_y, _WIRE_PEN)
            self._add_line(merge_x, top_y, merge_x, bot_y, _WIRE_PEN)

        # Exit wire from merge bar back to parent level
        self._add_line(merge_x, y + WIRE_Y, x + branch_w, y + WIRE_Y, _WIRE_PEN)
        return x + branch_w
