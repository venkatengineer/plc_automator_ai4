"""Lower Ladder Logic DSL AST nodes into DeltaForge shared IR."""

from __future__ import annotations

import re

from deltaforge.ladder.ast_nodes import (
    BranchNode,
    CoilNode,
    ContactNode,
    CounterNode,
    InstructionNode,
    LadderNode,
    LadderProgramNode,
    TimerNode,
)
from deltaforge.models.ir import (
    BranchIR,
    CoilIR,
    CoilKind,
    ConstructSupportIR,
    ContactIR,
    ContactKind,
    CounterIR,
    DeviceIR,
    InstructionIR,
    LadderElementIR,
    NetworkIR,
    ProgramIR,
    SourceLanguage,
    TimerIR,
)


# Heuristic pattern for explicit PLC device addresses (e.g. X0, Y10, M100, D0, T0, C0, S0, D0.0).
# Used only to flag hardware-dependent addresses as unverified until Milestone 5.
_EXPLICIT_DEVICE_RE = re.compile(r"^[XYMDTCS]\d+(?:\.\d+)?$", re.IGNORECASE)


def is_explicit_device_address(operand: str) -> bool:
    """Return True if an operand looks like an explicit PLC device address."""
    return bool(_EXPLICIT_DEVICE_RE.match(operand))


class LadderToIRLowerer:
    """Converts a validated LadderProgramNode AST into ProgramIR / NetworkIR."""

    def lower_program(
        self,
        program: LadderProgramNode,
        *,
        source_path: str,
        execution_order: int = 0,
    ) -> ProgramIR:
        """Lower a LadderProgramNode AST into a JSON-serializable ProgramIR."""
        supported: set[str] = {"program"}
        partially_supported: set[str] = set()
        notes: list[str] = []
        seen_devices: dict[str, DeviceIR] = {}

        networks: list[NetworkIR] = []
        for net in program.networks:
            supported.add("network")
            elements = [
                self._lower_node(
                    elem,
                    supported=supported,
                    partially_supported=partially_supported,
                    seen_devices=seen_devices,
                )
                for elem in net.elements
            ]
            networks.append(
                NetworkIR(
                    index=net.index,
                    label=net.label,
                    elements=elements,
                    instructions=[],
                )
            )

        if partially_supported:
            notes.append(
                "Hardware-dependent constructs (explicit device addresses, timers, "
                "counters, and INSTR placeholders) are preserved in IR but remain "
                "unverified until Milestone 5 CPU profile validation."
            )

        return ProgramIR(
            name=program.name,
            source_language=SourceLanguage.LADDER_DSL,
            source_path=source_path,
            execution_order=execution_order,
            variables=[],
            devices=list(seen_devices.values()),
            networks=networks,
            statements=[],
            comments=[c.text for c in program.comments],
            construct_support=ConstructSupportIR(
                fully_supported=sorted(supported),
                partially_supported=sorted(partially_supported),
                notes=notes,
            ),
            compiled=True,
        )

    def _lower_node(
        self,
        node: LadderNode,
        *,
        supported: set[str],
        partially_supported: set[str],
        seen_devices: dict[str, DeviceIR],
    ) -> LadderElementIR:
        if isinstance(node, ContactNode):
            supported.add(f"contact_{node.kind}")
            self._record_operand(node.operand, seen_devices, partially_supported)
            return ContactIR(
                operand=node.operand,
                kind=ContactKind(node.kind),
            )

        if isinstance(node, CoilNode):
            supported.add(f"coil_{node.kind}")
            self._record_operand(node.operand, seen_devices, partially_supported)
            return CoilIR(
                operand=node.operand,
                kind=CoilKind(node.kind),
            )

        if isinstance(node, BranchNode):
            supported.add("parallel_branch")
            paths: list[list[LadderElementIR]] = []
            for leg in node.legs:
                path = [
                    self._lower_node(
                        child,
                        supported=supported,
                        partially_supported=partially_supported,
                        seen_devices=seen_devices,
                    )
                    for child in leg.elements
                ]
                if any(isinstance(child, BranchNode) for child in leg.elements):
                    supported.add("nested_branch")
                paths.append(path)
            return BranchIR(paths=paths)

        if isinstance(node, TimerNode):
            partially_supported.add(f"timer:{node.timer_type}:{node.device}")
            self._record_device(node.device, "TIMER", seen_devices)
            return TimerIR(
                device=node.device,
                preset=node.preset,
                timer_type=node.timer_type,
            )

        if isinstance(node, CounterNode):
            partially_supported.add(f"counter:{node.counter_type}:{node.device}")
            self._record_device(node.device, "COUNTER", seen_devices)
            if node.reset_operand:
                self._record_operand(
                    node.reset_operand, seen_devices, partially_supported
                )
            return CounterIR(
                device=node.device,
                preset=node.preset,
                counter_type=node.counter_type,
                reset_operand=node.reset_operand,
            )

        if isinstance(node, InstructionNode):
            partially_supported.add(f"instruction:{node.mnemonic}")
            for op in node.operands:
                if not op.isdigit():
                    self._record_operand(op, seen_devices, partially_supported)
            return InstructionIR(
                mnemonic=node.mnemonic,
                operands=list(node.operands),
                line=node.span.line,
            )

        raise TypeError(f"Unsupported Ladder AST node: {type(node).__name__}")

    @staticmethod
    def _record_operand(
        operand: str,
        seen_devices: dict[str, DeviceIR],
        partially_supported: set[str],
    ) -> None:
        if is_explicit_device_address(operand):
            partially_supported.add(f"device_address:{operand}")
            if operand not in seen_devices:
                seen_devices[operand] = DeviceIR(address=operand, data_type="BOOL")

    @staticmethod
    def _record_device(
        device: str,
        data_type: str,
        seen_devices: dict[str, DeviceIR],
    ) -> None:
        if device not in seen_devices:
            seen_devices[device] = DeviceIR(address=device, data_type=data_type)
