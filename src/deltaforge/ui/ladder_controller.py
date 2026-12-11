"""Transactional Ladder IR edit controller with QUndoStack and topology checks."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QUndoCommand, QUndoStack

from deltaforge.ladder.lowering import LadderToIRLowerer
from deltaforge.ladder.parser import LadderParser
from deltaforge.ladder.serializer import LadderSerializer
from deltaforge.models.ir import (
    BranchIR,
    CoilIR,
    CoilKind,
    ContactIR,
    ContactKind,
    CounterIR,
    InstructionIR,
    LadderElementIR,
    NetworkIR,
    ProgramIR,
    SourceLanguage,
    TimerIR,
)


# Path format:
#   Network header: (net_pos,)
#   Top-level element in network: (net_pos, elem_idx)
#   Nested element inside BranchIR: (net_pos, branch_idx, leg_idx, inner_idx, ...)
ElementPath = tuple[int, ...]


class LadderEditError(ValueError):
    """Raised when a graphical Ladder edit violates topology or syntax rules."""


class _SnapshotUndoCommand(QUndoCommand):
    """Applies a validated ProgramIR snapshot transition on a controller."""

    def __init__(
        self,
        controller: LadderEditController,
        before_ir: ProgramIR,
        after_ir: ProgramIR,
        description: str,
    ) -> None:
        super().__init__(description)
        self._controller = controller
        self._before = deepcopy(before_ir)
        self._after = deepcopy(after_ir)
        self._first_redo = True

    def undo(self) -> None:
        self._controller._apply_ir_internal(deepcopy(self._before))

    def redo(self) -> None:
        if self._first_redo:
            self._first_redo = False
            self._controller._apply_ir_internal(deepcopy(self._after))
        else:
            self._controller._apply_ir_internal(deepcopy(self._after))


class LadderEditController(QObject):
    """Owns the current Ladder ProgramIR, Undo/Redo stack, and topology validation."""

    ir_changed = Signal(object)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._parser = LadderParser()
        self._lowerer = LadderToIRLowerer()
        self._serializer = LadderSerializer()
        self._undo_stack = QUndoStack(self)
        self._program_ir = ProgramIR(
            name="MainLadder",
            source_language=SourceLanguage.LADDER_DSL,
            source_path="",
            networks=[],
        )

    @property
    def undo_stack(self) -> QUndoStack:
        return self._undo_stack

    @property
    def program_ir(self) -> ProgramIR:
        return self._program_ir

    def set_program_ir(self, program: ProgramIR, *, clear_undo: bool = True) -> None:
        """Replace current IR (e.g. synced from text editor)."""
        self._program_ir = deepcopy(program)
        if clear_undo:
            self._undo_stack.clear()
        self.ir_changed.emit(self._program_ir)

    def _apply_ir_internal(self, program: ProgramIR) -> None:
        self._program_ir = program
        self.ir_changed.emit(self._program_ir)

    def _commit(self, candidate: ProgramIR, description: str) -> ProgramIR:
        """Validate candidate IR via Serializer + Parser before pushing onto QUndoStack."""
        try:
            dsl = self._serializer.serialize_program(candidate)
        except ValueError as exc:
            raise LadderEditError(str(exc)) from exc

        parse_res = self._parser.parse(dsl, file_path=candidate.source_path or None)
        if not parse_res.success or parse_res.program is None:
            msg = (
                parse_res.diagnostics[0].message
                if parse_res.diagnostics
                else "Invalid Ladder topology."
            )
            raise LadderEditError(msg)

        lowered = self._lowerer.lower_program(
            parse_res.program,
            source_path=candidate.source_path,
            execution_order=candidate.execution_order,
        )
        cmd = _SnapshotUndoCommand(self, self._program_ir, lowered, description)
        self._undo_stack.push(cmd)
        return self._program_ir

    def get_element(self, path: ElementPath) -> NetworkIR | LadderElementIR | None:
        """Resolve an ElementPath to its NetworkIR or LadderElementIR."""
        if not path:
            return None
        net_pos = path[0]
        if net_pos < 0 or net_pos >= len(self._program_ir.networks):
            return None
        net = self._program_ir.networks[net_pos]
        if len(path) == 1:
            return net
        return self._resolve_in_seq(net.elements, path[1:])

    @staticmethod
    def _resolve_in_seq(
        seq: list[LadderElementIR], sub_path: tuple[int, ...]
    ) -> LadderElementIR | None:
        idx = sub_path[0]
        if idx < 0 or idx >= len(seq):
            return None
        elem = seq[idx]
        if len(sub_path) == 1:
            return elem
        if not isinstance(elem, BranchIR) or len(sub_path) < 3:
            return None
        leg_idx = sub_path[1]
        if leg_idx < 0 or leg_idx >= len(elem.paths):
            return None
        return LadderEditController._resolve_in_seq(elem.paths[leg_idx], sub_path[2:])

    @staticmethod
    def _resolve_parent_list(
        program: ProgramIR, path: ElementPath
    ) -> tuple[list[LadderElementIR], int]:
        if len(path) < 2:
            raise LadderEditError("No element selected.")
        net_pos = path[0]
        if net_pos < 0 or net_pos >= len(program.networks):
            raise LadderEditError("Selected network no longer exists.")
        seq = program.networks[net_pos].elements
        rest = path[1:]
        while len(rest) > 1:
            if len(rest) < 3:
                raise LadderEditError("Invalid element path.")
            branch_idx, leg_idx = rest[0], rest[1]
            branch = seq[branch_idx]
            if not isinstance(branch, BranchIR):
                raise LadderEditError("Expected a parallel branch container.")
            seq = branch.paths[leg_idx]
            rest = rest[2:]
        return seq, rest[0]

    # --- Network operations ---

    def add_network(self, label: str = "") -> int:
        candidate = deepcopy(self._program_ir)
        next_idx = max((n.index for n in candidate.networks), default=-1) + 1
        net_label = label or f"Network {next_idx}"
        candidate.networks.append(
            NetworkIR(
                index=next_idx,
                label=net_label,
                elements=[
                    ContactIR(operand="Input0", kind=ContactKind.NO),
                    CoilIR(operand="Output0", kind=CoilKind.OUT),
                ],
            )
        )
        self._commit(candidate, f"Add Network {next_idx}")
        return len(self._program_ir.networks) - 1

    def delete_network(self, net_pos: int) -> None:
        candidate = deepcopy(self._program_ir)
        if net_pos < 0 or net_pos >= len(candidate.networks):
            raise LadderEditError("Select a network to delete.")
        removed = candidate.networks.pop(net_pos)
        self._commit(candidate, f"Delete Network {removed.index}")

    def set_network_label(self, net_pos: int, label: str) -> None:
        candidate = deepcopy(self._program_ir)
        if net_pos < 0 or net_pos >= len(candidate.networks):
            raise LadderEditError("Invalid network selection.")
        candidate.networks[net_pos].label = label.strip()
        self._commit(candidate, "Edit Network Label")

    # --- Element insertion operations ---

    def add_contact(
        self,
        target_path: ElementPath | None,
        *,
        operand: str = "NewContact",
        kind: ContactKind = ContactKind.NO,
        after: bool = False,
    ) -> None:
        candidate = deepcopy(self._program_ir)
        if not candidate.networks:
            raise LadderEditError("Create a network before adding contacts.")
        new_contact = ContactIR(operand=operand, kind=kind)

        if target_path is None or len(target_path) == 1:
            net_pos = target_path[0] if target_path else 0
            net = candidate.networks[net_pos]
            insert_at = self._first_output_index(net.elements)
            net.elements.insert(insert_at, new_contact)
        else:
            seq, idx = self._resolve_parent_list(candidate, target_path)
            insert_at = idx + 1 if after else idx
            seq.insert(insert_at, new_contact)

        self._commit(candidate, f"Add {kind.value.upper()} Contact")

    def add_coil(
        self,
        target_path: ElementPath | None,
        *,
        operand: str = "NewCoil",
        kind: CoilKind = CoilKind.OUT,
    ) -> None:
        candidate = deepcopy(self._program_ir)
        if not candidate.networks:
            raise LadderEditError("Create a network before adding coils.")
        net_pos = target_path[0] if target_path else 0
        candidate.networks[net_pos].elements.append(
            CoilIR(operand=operand, kind=kind)
        )
        self._commit(candidate, f"Add {kind.value.upper()} Coil")

    def add_timer(
        self,
        target_path: ElementPath | None,
        *,
        device: str = "T0",
        preset: int | str = 50,
        timer_type: str = "TON",
    ) -> None:
        candidate = deepcopy(self._program_ir)
        if not candidate.networks:
            raise LadderEditError("Create a network before adding a timer.")
        net_pos = target_path[0] if target_path else 0
        candidate.networks[net_pos].elements.append(
            TimerIR(device=device, preset=preset, timer_type=timer_type)
        )
        self._commit(candidate, f"Add {timer_type} Timer")

    def add_counter(
        self,
        target_path: ElementPath | None,
        *,
        device: str = "C0",
        preset: int | str = 10,
        counter_type: str = "CTU",
        reset_operand: str | None = None,
    ) -> None:
        candidate = deepcopy(self._program_ir)
        if not candidate.networks:
            raise LadderEditError("Create a network before adding a counter.")
        net_pos = target_path[0] if target_path else 0
        candidate.networks[net_pos].elements.append(
            CounterIR(
                device=device,
                preset=preset,
                counter_type=counter_type,
                reset_operand=reset_operand,
            )
        )
        self._commit(candidate, f"Add {counter_type} Counter")

    def add_instruction(
        self,
        target_path: ElementPath | None,
        *,
        mnemonic: str = "MOV",
        operands: list[str] | None = None,
    ) -> None:
        candidate = deepcopy(self._program_ir)
        if not candidate.networks:
            raise LadderEditError("Create a network before adding an instruction.")
        net_pos = target_path[0] if target_path else 0
        candidate.networks[net_pos].elements.append(
            InstructionIR(mnemonic=mnemonic, operands=operands or ["D0", "D10"])
        )
        self._commit(candidate, f"Add {mnemonic} Instruction")

    def create_parallel_branch(
        self,
        target_path: ElementPath | None,
        *,
        branch_operand: str = "BranchInput",
    ) -> None:
        candidate = deepcopy(self._program_ir)
        if not candidate.networks:
            raise LadderEditError("Create a network before adding a parallel branch.")

        new_contact = ContactIR(operand=branch_operand, kind=ContactKind.NO)
        if target_path is None or len(target_path) == 1:
            net_pos = target_path[0] if target_path else 0
            seq = candidate.networks[net_pos].elements
            first_out = self._first_output_index(seq)
            if first_out == 0:
                seq.insert(
                    0,
                    BranchIR(
                        paths=[
                            [ContactIR(operand="Input0", kind=ContactKind.NO)],
                            [new_contact],
                        ]
                    ),
                )
            else:
                target = seq[0]
                if isinstance(target, BranchIR):
                    target.paths.append([new_contact])
                else:
                    seq[0] = BranchIR(paths=[[target], [new_contact]])
        else:
            seq, idx = self._resolve_parent_list(candidate, target_path)
            target = seq[idx]
            if isinstance(target, BranchIR):
                target.paths.append([new_contact])
            elif isinstance(target, ContactIR):
                seq[idx] = BranchIR(paths=[[target], [new_contact]])
            else:
                raise LadderEditError(
                    "Select a contact or branch to create a parallel branch."
                )

        self._commit(candidate, "Create Parallel Branch")

    # --- Element deletion, movement, and property updates ---

    def delete_element(self, path: ElementPath) -> None:
        candidate = deepcopy(self._program_ir)
        if len(path) < 2:
            raise LadderEditError("Select a Ladder element to delete.")
        seq, idx = self._resolve_parent_list(candidate, path)
        seq.pop(idx)
        self._cleanup_branches(candidate.networks[path[0]].elements)
        self._commit(candidate, "Delete Ladder Element")

    def move_element(self, path: ElementPath, delta: int) -> ElementPath:
        candidate = deepcopy(self._program_ir)
        if len(path) < 2:
            raise LadderEditError("Select a Ladder element to move.")
        seq, idx = self._resolve_parent_list(candidate, path)
        new_idx = idx + delta
        if new_idx < 0 or new_idx >= len(seq):
            raise LadderEditError("Element cannot move further in that direction.")
        seq[idx], seq[new_idx] = seq[new_idx], seq[idx]
        self._commit(candidate, "Move Ladder Element")
        return path[:-1] + (new_idx,)

    def update_element_properties(
        self, path: ElementPath, updates: dict[str, Any]
    ) -> None:
        candidate = deepcopy(self._program_ir)
        if len(path) == 1:
            if "label" in updates:
                candidate.networks[path[0]].label = str(updates["label"]).strip()
            self._commit(candidate, "Update Network Properties")
            return

        seq, idx = self._resolve_parent_list(candidate, path)
        elem = seq[idx]

        if isinstance(elem, ContactIR):
            if "kind" in updates:
                elem.kind = ContactKind(updates["kind"])
            if "operand" in updates:
                op = str(updates["operand"]).strip()
                if not op:
                    raise LadderEditError("Contact operand cannot be empty.")
                elem.operand = op
        elif isinstance(elem, CoilIR):
            if "kind" in updates:
                elem.kind = CoilKind(updates["kind"])
            if "operand" in updates:
                op = str(updates["operand"]).strip()
                if not op:
                    raise LadderEditError("Coil operand cannot be empty.")
                elem.operand = op
        elif isinstance(elem, TimerIR):
            if "timer_type" in updates:
                elem.timer_type = str(updates["timer_type"]).upper()
            if "device" in updates:
                dev = str(updates["device"]).strip()
                if not dev:
                    raise LadderEditError("Timer device cannot be empty.")
                elem.device = dev
            if "preset" in updates:
                raw_p = str(updates["preset"]).strip()
                if not raw_p:
                    raise LadderEditError("Timer preset cannot be empty.")
                elem.preset = int(raw_p) if raw_p.isdigit() else raw_p
        elif isinstance(elem, CounterIR):
            if "counter_type" in updates:
                elem.counter_type = str(updates["counter_type"]).upper()
            if "device" in updates:
                dev = str(updates["device"]).strip()
                if not dev:
                    raise LadderEditError("Counter device cannot be empty.")
                elem.device = dev
            if "preset" in updates:
                raw_p = str(updates["preset"]).strip()
                if not raw_p:
                    raise LadderEditError("Counter preset cannot be empty.")
                elem.preset = int(raw_p) if raw_p.isdigit() else raw_p
            if "reset_operand" in updates:
                rst = str(updates["reset_operand"]).strip()
                elem.reset_operand = rst or None
        elif isinstance(elem, InstructionIR):
            if "mnemonic" in updates:
                mn = str(updates["mnemonic"]).strip().upper()
                if not mn:
                    raise LadderEditError("Instruction mnemonic cannot be empty.")
                elem.mnemonic = mn
            if "operands" in updates:
                raw_ops = updates["operands"]
                if isinstance(raw_ops, str):
                    elem.operands = [x for x in raw_ops.split() if x]
                else:
                    elem.operands = [str(x) for x in raw_ops]
        else:
            raise LadderEditError("Selected item has no editable properties.")

        self._commit(candidate, "Update Element Properties")

    @staticmethod
    def _first_output_index(elements: list[LadderElementIR]) -> int:
        for i, elem in enumerate(elements):
            if isinstance(elem, (CoilIR, TimerIR, CounterIR, InstructionIR)):
                return i
        return len(elements)

    @classmethod
    def _cleanup_branches(cls, seq: list[LadderElementIR]) -> None:
        idx = 0
        while idx < len(seq):
            elem = seq[idx]
            if isinstance(elem, BranchIR):
                for path in elem.paths:
                    cls._cleanup_branches(path)
                elem.paths = [p for p in elem.paths if p]
                if len(elem.paths) == 0:
                    seq.pop(idx)
                    continue
                if len(elem.paths) == 1:
                    sole = elem.paths[0]
                    seq[idx : idx + 1] = sole
                    idx += len(sole)
                    continue
            idx += 1
