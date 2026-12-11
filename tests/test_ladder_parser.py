"""Unit tests for the Ladder Logic DSL (.ldsl) Lark parser and topology validator."""

from deltaforge.ladder.ast_nodes import (
    BranchNode,
    CoilNode,
    ContactNode,
    CounterNode,
    InstructionNode,
    TimerNode,
)
from deltaforge.ladder.parser import LadderParser
from deltaforge.models.diagnostics import DiagnosticCategory, Severity


def test_contacts_series_coils_set_reset() -> None:
    src = """
    # Conveyor start/stop ladder
    PROGRAM ConveyorLadder

    NETWORK 0 "Series Interlock"
      // Symbolic and explicit device operands
      NO StartBtn
      NC EmergencyStop
      NO X0
      OUT MotorRun

    NETWORK 1 "Latch"
      NO StartPulse
      SET M0

    NETWORK 2 "Unlatch"
      NO StopBtn
      RESET M0

    END_PROGRAM
    """
    res = LadderParser().parse(src, file_path="programs/conveyor.ldsl")
    assert res.success is True
    assert res.program is not None
    assert res.program.name == "ConveyorLadder"
    assert len(res.comments) == 2
    assert len(res.program.networks) == 3

    net0 = res.program.networks[0]
    assert net0.index == 0
    assert net0.label == "Series Interlock"
    assert isinstance(net0.elements[0], ContactNode)
    assert net0.elements[0].kind == "no"
    assert isinstance(net0.elements[1], ContactNode)
    assert net0.elements[1].kind == "nc"
    assert isinstance(net0.elements[3], CoilNode)
    assert net0.elements[3].kind == "out"

    net1 = res.program.networks[1]
    assert isinstance(net1.elements[1], CoilNode)
    assert net1.elements[1].kind == "set"

    net2 = res.program.networks[2]
    assert isinstance(net2.elements[1], CoilNode)
    assert net2.elements[1].kind == "reset"


def test_parallel_and_nested_branches() -> None:
    src = """
    PROGRAM BranchDemo
    NETWORK 0 "Seal-In with Nested Branch"
      BRANCH {
        | NO AutoMode
          BRANCH {
            | NO SensorA
            | NO SensorB
          }
        | NO MotorRun  NC FaultTrip
      }
      NO StopNC
      OUT MotorRun
    END_PROGRAM
    """
    res = LadderParser().parse(src, file_path="programs/branches.ldsl")
    assert res.success is True
    assert res.program is not None
    elems = res.program.networks[0].elements
    assert isinstance(elems[0], BranchNode)
    assert len(elems[0].legs) == 2
    nested = elems[0].legs[0].elements[1]
    assert isinstance(nested, BranchNode)
    assert len(nested.legs) == 2
    assert isinstance(elems[1], ContactNode)
    assert isinstance(elems[2], CoilNode)


def test_timers_counters_and_instruction_placeholders() -> None:
    src = """
    PROGRAM TimersCounters
    NETWORK 0 "On Delay Timer"
      NO MotorRun
      TON T0 PRESET 50

    NETWORK 1 "Up Counter with Reset"
      NO PartSensor
      CTU C0 PRESET 10 RESET_ON ResetCounter

    NETWORK 2 "Instruction Placeholder"
      NO EnableMove
      INSTR MOV D0 D10
    END_PROGRAM
    """
    res = LadderParser().parse(src, file_path="programs/tc.ldsl")
    assert res.success is True
    assert res.program is not None

    t_node = res.program.networks[0].elements[1]
    assert isinstance(t_node, TimerNode)
    assert t_node.timer_type == "TON"
    assert t_node.device == "T0"
    assert t_node.preset == 50

    c_node = res.program.networks[1].elements[1]
    assert isinstance(c_node, CounterNode)
    assert c_node.counter_type == "CTU"
    assert c_node.device == "C0"
    assert c_node.preset == 10
    assert c_node.reset_operand == "ResetCounter"

    instr_node = res.program.networks[2].elements[1]
    assert isinstance(instr_node, InstructionNode)
    assert instr_node.mnemonic == "MOV"
    assert instr_node.operands == ["D0", "D10"]


def test_malformed_syntax_missing_operand_and_missing_end_program() -> None:
    # Missing END_PROGRAM
    src_eof = """PROGRAM Incomplete
NETWORK 0 "No End"
  NO X0
  OUT Y0
"""
    res_eof = LadderParser().parse(src_eof, file_path="programs/eof.ldsl")
    assert res_eof.success is False
    assert res_eof.diagnostics[0].code == "DF-SYN-103"
    assert res_eof.diagnostics[0].file == "programs/eof.ldsl"
    assert res_eof.diagnostics[0].line is not None
    assert res_eof.diagnostics[0].column is not None

    # Missing operand
    src_missing_op = """PROGRAM MissingOp
NETWORK 0
  NO
  OUT Y0
END_PROGRAM
"""
    res_op = LadderParser().parse(src_missing_op, file_path="programs/op.ldsl")
    assert res_op.success is False
    assert res_op.diagnostics[0].code == "DF-SYN-102"
    assert res_op.diagnostics[0].line == 4
    assert res_op.diagnostics[0].column is not None

    # Unsupported IL mnemonic
    src_il = """PROGRAM UnsupportedIL
NETWORK 0
  LD X0
  OUT Y0
END_PROGRAM
"""
    res_il = LadderParser().parse(src_il, file_path="programs/il.ldsl")
    assert res_il.success is False
    assert res_il.diagnostics[0].code == "DF-SYN-104"
    assert res_il.diagnostics[0].line == 3


def test_invalid_branch_topology_and_coil_placement() -> None:
    # Single-leg branch + empty leg
    src_branch = """PROGRAM BadBranch
NETWORK 0
  BRANCH {
    | NO X0
  }
  OUT Y0
END_PROGRAM
"""
    res_b = LadderParser().parse(src_branch, file_path="programs/bad_branch.ldsl")
    assert res_b.success is False
    assert any(d.code == "DF-SYN-105" for d in res_b.diagnostics)

    # Coil before contact in series
    src_coil = """PROGRAM BadCoil
NETWORK 0
  OUT Y0
  NO X1
END_PROGRAM
"""
    res_c = LadderParser().parse(src_coil, file_path="programs/bad_coil.ldsl")
    assert res_c.success is False
    assert any(
        d.code == "DF-SYN-106"
        and d.severity == Severity.ERROR
        and d.category == DiagnosticCategory.SYNTAX
        and d.line == 4
        for d in res_c.diagnostics
    )

    # Network missing output + duplicate network index
    src_no_out = """PROGRAM NoOut
NETWORK 0
  NO X0
NETWORK 0
  NO X1
  OUT Y1
END_PROGRAM
"""
    res_no = LadderParser().parse(src_no_out, file_path="programs/no_out.ldsl")
    assert res_no.success is False
    codes = {d.code for d in res_no.diagnostics}
    assert "DF-SYN-107" in codes
    assert "DF-SYN-108" in codes
