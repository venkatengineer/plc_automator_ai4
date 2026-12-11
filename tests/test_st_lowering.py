"""Tests for ST AST-to-IR lowering and JSON round-trip serialization."""

from deltaforge.models.ir import (
    IRAssignStmt,
    IRCaseStmt,
    IRForStmt,
    IRIfStmt,
    IRRepeatStmt,
    IRWhileStmt,
    ProgramIR,
    ProjectIR,
    SourceLanguage,
)
from deltaforge.st.lowering import STToIRLowerer
from deltaforge.st.parser import STParser


def test_st_ast_to_ir_and_json_roundtrip() -> None:
    src = """
    (* Main conveyor sequence *)
    PROGRAM ConveyorSeq
    VAR
        StartBtn : BOOL := FALSE;
        State : INT := 0;
        Speed : REAL := 12.5;
        Idx : INT := 0;
    END_VAR
    IF StartBtn AND (State = 0) THEN
        State := 1;
    ELSIF NOT StartBtn THEN
        State := 0;
    ELSE
        State := 2;
    END_IF;

    CASE State OF
        0:
            Speed := 0.0;
        1..2:
            Speed := ABS(Speed);
        ELSE
            Speed := 0.0;
    END_CASE;

    FOR Idx := 1 TO 4 BY 1 DO
        State := State + 1;
    END_FOR;

    WHILE State > 10 DO
        State := State - 1;
    END_WHILE;

    REPEAT
        State := State + 1;
    UNTIL State >= 5
    END_REPEAT;
    END_PROGRAM
    """
    parse_res = STParser().parse(src, file_path="programs/conveyor.st")
    assert parse_res.success is True
    assert parse_res.program is not None

    prog_ir = STToIRLowerer().lower_program(
        parse_res.program,
        source_path="programs/conveyor.st",
        execution_order=2,
    )

    assert prog_ir.compiled is True
    assert prog_ir.source_language == SourceLanguage.ST
    assert prog_ir.execution_order == 2
    assert prog_ir.networks == []
    assert len(prog_ir.variables) == 4
    assert len(prog_ir.statements) == 5
    assert isinstance(prog_ir.statements[0], IRIfStmt)
    assert isinstance(prog_ir.statements[1], IRCaseStmt)
    assert isinstance(prog_ir.statements[2], IRForStmt)
    assert isinstance(prog_ir.statements[3], IRWhileStmt)
    assert isinstance(prog_ir.statements[4], IRRepeatStmt)
    assert prog_ir.construct_support is not None
    assert "if_statement" in prog_ir.construct_support.fully_supported
    assert "call:ABS" in prog_ir.construct_support.partially_supported

    proj_ir = ProjectIR(
        project_name="PlantCell",
        hardware_family="UNKNOWN",
        hardware_model="UNKNOWN",
        execution_order=["ConveyorSeq"],
        programs=[prog_ir],
    )
    raw_json = proj_ir.to_json()
    restored = ProjectIR.from_json(raw_json)
    assert restored == proj_ir
    assert isinstance(restored.programs[0], ProgramIR)
    assert isinstance(restored.programs[0].statements[0].branches[0].body[0], IRAssignStmt)
