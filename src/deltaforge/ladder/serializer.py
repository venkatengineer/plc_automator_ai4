"""Serializer from DeltaForge shared IR (ProgramIR / NetworkIR) to Ladder DSL."""

from __future__ import annotations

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


class LadderSerializer:
    """Serializes ProgramIR / NetworkIR back into readable DeltaForge Ladder DSL."""

    def serialize_program(self, program: ProgramIR) -> str:
        """Convert a Ladder ProgramIR into formatted .ldsl source text."""
        if program.source_language != SourceLanguage.LADDER_DSL:
            raise ValueError(
                f"Cannot serialize program {program.name!r} of language "
                f"{program.source_language.value!r} as Ladder DSL."
            )

        lines: list[str] = []
        for comment in program.comments:
            stripped = comment.strip()
            if stripped.startswith("#") or stripped.startswith("//"):
                lines.append(stripped)
            else:
                lines.append(f"# {stripped}")
        if program.comments:
            lines.append("")

        lines.append(f"PROGRAM {program.name}")
        lines.append("")

        for net in program.networks:
            lines.extend(self.serialize_network_lines(net))
            lines.append("")

        lines.append("END_PROGRAM")
        return "\n".join(lines) + "\n"

    def serialize_network(self, network: NetworkIR) -> str:
        """Serialize a single NetworkIR to Ladder DSL text."""
        return "\n".join(self.serialize_network_lines(network))

    def serialize_network_lines(self, network: NetworkIR) -> list[str]:
        """Return formatted DSL lines for one NetworkIR."""
        header = f"NETWORK {network.index}"
        if network.label:
            escaped = network.label.replace("\\", "\\\\").replace('"', '\\"')
            header += f' "{escaped}"'
        lines = [header]
        if network.comment:
            lines.append(f"  # {network.comment}")
        for elem in network.elements:
            lines.extend(self._serialize_element(elem, indent="  "))
        return lines

    def _serialize_element(self, elem: LadderElementIR, indent: str) -> list[str]:
        if isinstance(elem, ContactIR):
            if elem.kind == ContactKind.NO:
                return [f"{indent}NO {elem.operand}"]
            if elem.kind == ContactKind.NC:
                return [f"{indent}NC {elem.operand}"]
            raise ValueError(
                f"Unsupported ContactKind {elem.kind.value!r} in Ladder DSL serializer."
            )

        if isinstance(elem, CoilIR):
            if elem.kind == CoilKind.OUT:
                return [f"{indent}OUT {elem.operand}"]
            if elem.kind == CoilKind.SET:
                return [f"{indent}SET {elem.operand}"]
            if elem.kind == CoilKind.RESET:
                return [f"{indent}RESET {elem.operand}"]
            raise ValueError(
                f"Unsupported CoilKind {elem.kind.value!r} in Ladder DSL serializer."
            )

        if isinstance(elem, TimerIR):
            t_type = elem.timer_type.upper()
            if t_type not in ("TON", "TOF"):
                raise ValueError(
                    f"Unsupported TimerIR type {elem.timer_type!r} in Ladder DSL serializer."
                )
            return [f"{indent}{t_type} {elem.device} PRESET {elem.preset}"]

        if isinstance(elem, CounterIR):
            c_type = elem.counter_type.upper()
            if c_type not in ("CTU", "CTD"):
                raise ValueError(
                    f"Unsupported CounterIR type {elem.counter_type!r} in Ladder DSL serializer."
                )
            line = f"{indent}{c_type} {elem.device} PRESET {elem.preset}"
            if elem.reset_operand:
                line += f" RESET_ON {elem.reset_operand}"
            return [line]

        if isinstance(elem, InstructionIR):
            ops = " ".join(elem.operands)
            return [f"{indent}INSTR {elem.mnemonic}" + (f" {ops}" if ops else "")]

        if isinstance(elem, BranchIR):
            lines = [f"{indent}BRANCH {{"]
            for path in elem.paths:
                if not path:
                    raise ValueError("Cannot serialize empty BranchIR path.")
                first_lines = self._serialize_element(path[0], indent="")
                lines.append(f"{indent}  | {first_lines[0]}")
                for cont in first_lines[1:]:
                    lines.append(f"{indent}    {cont}")
                for child in path[1:]:
                    lines.extend(self._serialize_element(child, indent=f"{indent}    "))
            lines.append(f"{indent}}}")
            return lines

        raise ValueError(
            f"Unsupported IR element {type(elem).__name__!r} in Ladder DSL serializer."
        )


def serialize_program_ir(program: ProgramIR) -> str:
    """Convenience wrapper to serialize a Ladder ProgramIR to .ldsl text."""
    return LadderSerializer().serialize_program(program)
