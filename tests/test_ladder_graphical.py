"""Tests for graphical Ladder editor controller, canvas, properties, sync, and undo/redo."""

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from deltaforge.models.ir import (
    BranchIR,
    CoilIR,
    CoilKind,
    ContactIR,
    ContactKind,
    CounterIR,
    InstructionIR,
    NetworkIR,
    ProgramIR,
    SourceLanguage,
    TimerIR,
)
from deltaforge.ui.ladder_canvas import LadderCanvasView
from deltaforge.ui.ladder_controller import LadderEditController, LadderEditError
from deltaforge.ui.ladder_editor import LadderProgramWorkspace
from deltaforge.ui.ladder_items import LadderElementItem, NetworkHeaderItem


def _app() -> QApplication:
    return QApplication.instance() or QApplication([])


def test_graphical_controller_edits_properties_undo_redo_and_guards() -> None:
    _app()
    ctrl = LadderEditController()
    ctrl.set_program_ir(
        ProgramIR(
            name="Conveyor",
            source_language=SourceLanguage.LADDER_DSL,
            source_path="programs/conveyor.ldsl",
            networks=[
                NetworkIR(
                    index=0,
                    label="StartStop",
                    elements=[
                        ContactIR(operand="StartBtn", kind=ContactKind.NO),
                        CoilIR(operand="MotorRun", kind=CoilKind.OUT),
                    ],
                )
            ],
        )
    )

    # Add series contact, parallel branch, timer, counter, instruction
    ctrl.add_contact((0, 0), operand="StopNC", kind=ContactKind.NC, after=True)
    assert len(ctrl.program_ir.networks[0].elements) == 3

    ctrl.create_parallel_branch((0, 0), branch_operand="MotorRun")
    assert isinstance(ctrl.program_ir.networks[0].elements[0], BranchIR)
    assert len(ctrl.program_ir.networks[0].elements[0].paths) == 2

    ctrl.add_timer((0,), device="T0", preset=50, timer_type="TON")
    ctrl.add_counter((0,), device="C0", preset=10, counter_type="CTU", reset_operand="RstC0")
    ctrl.add_instruction((0,), mnemonic="MOV", operands=["D0", "D10"])

    # Update properties on contact, coil, timer, counter, instruction, network label
    ctrl.update_element_properties((0,), {"label": "UpdatedStartStop"})
    assert ctrl.program_ir.networks[0].label == "UpdatedStartStop"

    ctrl.update_element_properties((0, 0, 1, 0), {"kind": "nc", "operand": "SealIn"})
    seal = ctrl.get_element((0, 0, 1, 0))
    assert isinstance(seal, ContactIR)
    assert seal.kind == ContactKind.NC and seal.operand == "SealIn"

    ctrl.update_element_properties((0, 2), {"kind": "set", "operand": "M0"})
    coil = ctrl.get_element((0, 2))
    assert isinstance(coil, CoilIR) and coil.kind == CoilKind.SET

    ctrl.update_element_properties((0, 3), {"timer_type": "TOF", "preset": "75"})
    tmr = ctrl.get_element((0, 3))
    assert isinstance(tmr, TimerIR) and tmr.timer_type == "TOF" and tmr.preset == 75

    ctrl.update_element_properties((0, 4), {"reset_operand": "ClearBtn"})
    cnt = ctrl.get_element((0, 4))
    assert isinstance(cnt, CounterIR) and cnt.reset_operand == "ClearBtn"

    ctrl.update_element_properties((0, 5), {"mnemonic": "ADD", "operands": "D1 D2 D3"})
    inst = ctrl.get_element((0, 5))
    assert isinstance(inst, InstructionIR) and inst.mnemonic == "ADD" and inst.operands == ["D1", "D2", "D3"]

    # Invalid move: moving coil before contact is rejected without mutating IR
    snapshot_before_err = ctrl.program_ir.to_dict()
    with pytest.raises(LadderEditError):
        ctrl.move_element((0, 2), -1)
    assert ctrl.program_ir.to_dict() == snapshot_before_err

    # Undo & Redo
    assert ctrl.undo_stack.canUndo() is True
    ctrl.undo_stack.undo()
    inst_after_undo = ctrl.get_element((0, 5))
    assert isinstance(inst_after_undo, InstructionIR) and inst_after_undo.mnemonic == "MOV"
    ctrl.undo_stack.redo()
    inst_after_redo = ctrl.get_element((0, 5))
    assert isinstance(inst_after_redo, InstructionIR) and inst_after_redo.mnemonic == "ADD"

    # Delete one leg of a 2-leg branch unwraps remaining leg cleanly
    ctrl.delete_element((0, 0, 1, 0))
    assert isinstance(ctrl.program_ir.networks[0].elements[0], ContactIR)
    assert ctrl.program_ir.networks[0].elements[0].operand == "StartBtn"

    # Add & delete network
    pos = ctrl.add_network("Second")
    assert len(ctrl.program_ir.networks) == 2
    ctrl.delete_network(pos)
    assert len(ctrl.program_ir.networks) == 1


def test_canvas_renders_nested_branches_and_all_primitives() -> None:
    _app()
    canvas = LadderCanvasView()
    ir = ProgramIR(
        name="RenderDemo",
        source_language=SourceLanguage.LADDER_DSL,
        source_path="programs/demo.ldsl",
        networks=[
            NetworkIR(
                index=0,
                label="Nested",
                elements=[
                    BranchIR(
                        paths=[
                            [ContactIR(operand="A", kind=ContactKind.NO)],
                            [
                                BranchIR(
                                    paths=[
                                        [ContactIR(operand="B", kind=ContactKind.NC)],
                                        [ContactIR(operand="C", kind=ContactKind.NO)],
                                    ]
                                )
                            ],
                        ]
                    ),
                    TimerIR(device="T0", preset=25, timer_type="TON"),
                    CounterIR(device="C0", preset=5, counter_type="CTU", reset_operand="R0"),
                    InstructionIR(mnemonic="MOV", operands=["D0", "D1"]),
                    CoilIR(operand="Y0", kind=CoilKind.RESET),
                ],
            )
        ],
    )
    canvas.render_program(ir)
    items = canvas.scene().items()
    elem_items = [i for i in items if isinstance(i, LadderElementItem)]
    headers = [i for i in items if isinstance(i, NetworkHeaderItem)]
    assert len(headers) == 1
    assert len(elem_items) == 7  # 3 contacts + timer + counter + instr + coil

    canvas.select_path((0, 0, 1, 0, 0, 0))
    assert canvas.selected_path == (0, 0, 1, 0, 0, 0)


def test_bidirectional_sync_and_invalid_dsl_preservation(tmp_path: Path) -> None:
    _app()
    ldsl_file = tmp_path / "cell.ldsl"
    initial = """PROGRAM Cell
NETWORK 0 "Main"
  NO StartBtn
  OUT MotorRun
END_PROGRAM
"""
    ldsl_file.write_text(initial, encoding="utf-8")
    ws = LadderProgramWorkspace(ldsl_file, initial, project_variables=["StartBtn", "MotorRun"])

    # 1. Graphical edit -> updates IR and serializes into Text editor
    ws.switch_to_graphical(interactive=False)
    ws.canvas.select_path((0, 0))
    ws.toolbar.act_insert_series.trigger()
    assert "SeriesContact" in ws.code_editor.toPlainText()
    assert ws.code_editor.document().isModified() is True

    # Undo reverts both graphical IR and text editor!
    ws.toolbar.act_undo.trigger()
    assert "SeriesContact" not in ws.code_editor.toPlainText()

    # 2. Text edit -> updates IR and graphical canvas
    ws.switch_to_text()
    ws.code_editor.setPlainText(
        """PROGRAM Cell
NETWORK 0 "UpdatedFromText"
  BRANCH {
    | NO StartBtn
    | NO MotorRun
  }
  NC FaultTrip
  SET MotorRun
END_PROGRAM
"""
    )
    assert ws.sync_from_text() is True
    assert ws.has_text_errors is False
    assert isinstance(ws.controller.program_ir.networks[0].elements[0], BranchIR)
    assert ws.controller.program_ir.networks[0].label == "UpdatedFromText"

    # 3. Invalid DSL preserves last valid graphical IR without crashing
    last_valid_snapshot = ws.controller.program_ir.to_dict()
    ws.code_editor.setPlainText("PROGRAM Cell\nNETWORK 0\n  OUT Y0\n  NO X1\nEND_PROGRAM\n")
    assert ws.sync_from_text() is False
    assert ws.has_text_errors is True
    assert ws.controller.program_ir.to_dict() == last_valid_snapshot

    ws.switch_to_graphical(interactive=False)
    assert ws.toolbar.isEnabled() is False
    assert ws.properties_panel.isEnabled() is False
