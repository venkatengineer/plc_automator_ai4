"""Tests for Ladder DSL AST-to-IR lowering and JSON round-trip."""

from deltaforge.ladder.lowering import LadderToIRLowerer
from deltaforge.ladder.parser import LadderParser
from deltaforge.models.ir import (
    BranchIR,
    CoilIR,
    CoilKind,
    ContactIR,
    ContactKind,
    CounterIR,
    InstructionIR,
    ProgramIR,
    ProjectIR,
    SourceLanguage,
    TimerIR,
)


def test_ladder_ast_to_ir_preserves_topology_and_roundtrips_json() -> None:
    src = """
    # Cell safety & cycle ladder
    PROGRAM CellLadder

    NETWORK 0 "Start-Stop"
      BRANCH {
        | NO StartBtn
        | NO MotorRun
          BRANCH {
            | NO AutoSeal
            | NO BypassKey
          }
      }
      NC EStopOK
      OUT MotorRun

    NETWORK 1 "Timers Counters and Instructions"
      NO MotorRun
      TON T0 PRESET 50
      CTU C0 PRESET 12 RESET_ON ResetC0
      INSTR MOV D0 D10
      SET Y0

    END_PROGRAM
    """
    parse_res = LadderParser().parse(src, file_path="programs/cell.ldsl")
    assert parse_res.success is True
    assert parse_res.program is not None

    prog_ir = LadderToIRLowerer().lower_program(
        parse_res.program,
        source_path="programs/cell.ldsl",
        execution_order=1,
    )

    assert prog_ir.source_language == SourceLanguage.LADDER_DSL
    assert prog_ir.execution_order == 1
    assert prog_ir.statements == []
    assert len(prog_ir.networks) == 2
    assert prog_ir.networks[0].index == 0
    assert prog_ir.networks[0].label == "Start-Stop"

    # Branch topology is preserved without flattening
    branch = prog_ir.networks[0].elements[0]
    assert isinstance(branch, BranchIR)
    assert len(branch.paths) == 2
    assert isinstance(branch.paths[0][0], ContactIR)
    assert branch.paths[0][0].kind == ContactKind.NO
    assert isinstance(branch.paths[1][1], BranchIR)
    assert len(branch.paths[1][1].paths) == 2

    nc_contact = prog_ir.networks[0].elements[1]
    assert isinstance(nc_contact, ContactIR)
    assert nc_contact.kind == ContactKind.NC
    coil_out = prog_ir.networks[0].elements[2]
    assert isinstance(coil_out, CoilIR)
    assert coil_out.kind == CoilKind.OUT

    # Timers, counters, instructions, SET
    net1_elems = prog_ir.networks[1].elements
    assert isinstance(net1_elems[1], TimerIR)
    assert isinstance(net1_elems[2], CounterIR)
    assert isinstance(net1_elems[3], InstructionIR)
    assert isinstance(net1_elems[4], CoilIR)
    assert net1_elems[4].kind == CoilKind.SET

    assert prog_ir.construct_support is not None
    assert "nested_branch" in prog_ir.construct_support.fully_supported
    assert any(
        item.startswith("timer:TON:T0")
        for item in prog_ir.construct_support.partially_supported
    )
    assert any(
        item.startswith("instruction:MOV")
        for item in prog_ir.construct_support.partially_supported
    )

    proj_ir = ProjectIR(
        project_name="MixedCell",
        hardware_family="UNKNOWN",
        hardware_model="UNKNOWN",
        execution_order=["CellLadder"],
        programs=[prog_ir],
    )
    restored = ProjectIR.from_json(proj_ir.to_json())
    assert restored == proj_ir
    assert isinstance(restored.programs[0], ProgramIR)
