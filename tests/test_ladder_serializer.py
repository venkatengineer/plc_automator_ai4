"""Tests for IR-to-Ladder-DSL serialization and bidirectional round-trips."""

import pytest

from deltaforge.ladder.lowering import LadderToIRLowerer
from deltaforge.ladder.parser import LadderParser
from deltaforge.ladder.serializer import LadderSerializer
from deltaforge.models.ir import (
    BranchIR,
    CoilIR,
    CoilKind,
    ContactIR,
    ContactKind,
    InstructionIR,
    NetworkIR,
    ProgramIR,
    SourceLanguage,
)


def _normalize_lines(program: ProgramIR) -> dict:
    data = program.to_dict()

    def _clear_line(elem: dict) -> None:
        if elem.get("element_type") == "instruction":
            elem["line"] = None
        elif elem.get("element_type") == "branch":
            for path in elem.get("paths", []):
                for child in path:
                    _clear_line(child)

    for net in data.get("networks", []):
        for elem in net.get("elements", []):
            _clear_line(elem)
    return data


def test_ir_to_dsl_roundtrip_preserves_nested_branches_and_all_elements() -> None:
    original_dsl = """# Safety and conveyor cycle
PROGRAM ConveyorCycle

NETWORK 0 "Start-Stop Latch"
  BRANCH {
    | NO StartBtn
    | NO MotorRun
      BRANCH {
        | NO AutoSeal
        | NO MaintBypass
      }
  }
  NC EStopOK
  OUT MotorRun

NETWORK 1 "Latch and Reset"
  NO StartPulse
  SET M0

NETWORK 2 "Unlatch"
  NO ResetBtn
  RESET M0

NETWORK 3 "Timer Counter and Instruction"
  NO MotorRun
  TON T0 PRESET 50
  TOF T1 PRESET DelayPreset
  CTU C0 PRESET 12 RESET_ON ResetC0
  CTD C1 PRESET 5
  INSTR MOV D0 D10

END_PROGRAM
"""
    parser = LadderParser()
    lowerer = LadderToIRLowerer()
    serializer = LadderSerializer()

    res1 = parser.parse(original_dsl, file_path="programs/cycle.ldsl")
    assert res1.success is True and res1.program is not None
    ir1 = lowerer.lower_program(
        res1.program, source_path="programs/cycle.ldsl", execution_order=0
    )

    emitted_dsl = serializer.serialize_program(ir1)

    res2 = parser.parse(emitted_dsl, file_path="programs/cycle.ldsl")
    assert res2.success is True and res2.program is not None
    ir2 = lowerer.lower_program(
        res2.program, source_path="programs/cycle.ldsl", execution_order=0
    )

    assert _normalize_lines(ir2) == _normalize_lines(ir1)

    # Canonical DSL round-trips identically including line numbers
    emitted_dsl_2 = serializer.serialize_program(ir2)
    assert emitted_dsl_2 == emitted_dsl
    res3 = parser.parse(emitted_dsl_2, file_path="programs/cycle.ldsl")
    assert res3.success is True and res3.program is not None
    ir3 = lowerer.lower_program(
        res3.program, source_path="programs/cycle.ldsl", execution_order=0
    )
    assert ir3 == ir2


def test_serializer_rejects_unsupported_elements_explicitly() -> None:
    serializer = LadderSerializer()

    with pytest.raises(ValueError, match="Unsupported ContactKind"):
        serializer.serialize_program(
            ProgramIR(
                name="BadContact",
                source_language=SourceLanguage.LADDER_DSL,
                source_path="programs/bad.ldsl",
                networks=[
                    NetworkIR(
                        index=0,
                        elements=[
                            ContactIR(operand="X0", kind=ContactKind.RISING),
                            CoilIR(operand="Y0", kind=CoilKind.OUT),
                        ],
                    )
                ],
            )
        )

    with pytest.raises(ValueError, match="Unsupported CoilKind"):
        serializer.serialize_program(
            ProgramIR(
                name="BadCoil",
                source_language=SourceLanguage.LADDER_DSL,
                source_path="programs/bad.ldsl",
                networks=[
                    NetworkIR(
                        index=0,
                        elements=[
                            ContactIR(operand="X0", kind=ContactKind.NO),
                            CoilIR(operand="Y0", kind=CoilKind.NEGATED),
                        ],
                    )
                ],
            )
        )

    with pytest.raises(ValueError, match="empty BranchIR path"):
        serializer.serialize_network(
            NetworkIR(
                index=0,
                elements=[BranchIR(paths=[[], [ContactIR(operand="X0")]]), InstructionIR("NOP")],
            )
        )
