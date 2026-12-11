"""End-to-end tests for the DeltaForge CLI."""

import json
from pathlib import Path

from deltaforge.cli.main import (
    EXIT_OK,
    EXIT_USAGE_OR_IO_ERROR,
    EXIT_VALIDATION_ERROR,
    main,
)


def test_cli_full_workflow_json(tmp_path: Path, capsys) -> None:
    proj_dir = tmp_path / "PackagingLine"

    rc = main(["init", "PackagingLine", "--dir", str(proj_dir), "--json"])
    assert rc == EXIT_OK
    init_out = json.loads(capsys.readouterr().out)
    assert init_out["status"] == "created"
    assert init_out["project"]["name"] == "PackagingLine"

    rc = main(["project", "info", "--project", str(proj_dir), "--json"])
    assert rc == EXIT_OK
    info_out = json.loads(capsys.readouterr().out)
    assert info_out["project"]["hardware"]["family"] == "UNKNOWN"

    rc = main(
        [
            "program",
            "add",
            "InfeedRungs",
            "--format",
            "ldsl",
            "--project",
            str(proj_dir),
            "--json",
        ]
    )
    assert rc == EXIT_OK
    add_out = json.loads(capsys.readouterr().out)
    assert add_out["program"]["path"] == "programs/infeedrungs.ldsl"

    rc = main(["devices", "list", "--project", str(proj_dir), "--json"])
    assert rc == EXIT_OK
    dev_out = json.loads(capsys.readouterr().out)
    families = [p["family"] for p in dev_out["available_profiles"]]
    assert families == ["UNKNOWN", "DVP", "AS", "AH"]

    rc = main(["check", "--project", str(proj_dir), "--json"])
    assert rc == EXIT_OK
    check_out = json.loads(capsys.readouterr().out)
    assert check_out["is_valid"] is True
    assert check_out["hardware_verified"] is False

    rc = main(["build", "--project", str(proj_dir), "--json"])
    assert rc == EXIT_OK
    build_out = json.loads(capsys.readouterr().out)
    assert build_out["success"] is True
    assert (proj_dir / "build" / "project_ir.json").is_file()

    export_dir = tmp_path / "exported_bundle"
    rc = main(
        [
            "export",
            "--project",
            str(proj_dir),
            "--output",
            str(export_dir),
            "--json",
        ]
    )
    assert rc == EXIT_OK
    exp_out = json.loads(capsys.readouterr().out)
    assert exp_out["success"] is True
    assert exp_out["ispsoft_native"] is False
    assert (export_dir / "ISPSOFT_INTEROP_NOTE.md").is_file()
    assert not list(export_dir.rglob("*.isp"))


def test_cli_exit_codes_on_errors(tmp_path: Path, capsys) -> None:
    # Non-existent project returns EXIT_USAGE_OR_IO_ERROR (2)
    rc = main(["project", "info", "--project", str(tmp_path / "missing"), "--json"])
    assert rc == EXIT_USAGE_OR_IO_ERROR
    err_out = json.loads(capsys.readouterr().out)
    assert "error" in err_out

    # Project with missing source file returns EXIT_VALIDATION_ERROR (1)
    proj_dir = tmp_path / "BadCheck"
    assert main(["init", "BadCheck", "--dir", str(proj_dir)]) == EXIT_OK
    capsys.readouterr()
    (proj_dir / "programs" / "main.st").unlink()

    rc = main(["check", "--project", str(proj_dir), "--json"])
    assert rc == EXIT_VALIDATION_ERROR
    check_out = json.loads(capsys.readouterr().out)
    assert check_out["is_valid"] is False


def test_cli_st_validation_and_build_ir(tmp_path: Path, capsys) -> None:
    proj_dir = tmp_path / "STLine"
    assert main(["init", "STLine", "--dir", str(proj_dir), "--json"]) == EXIT_OK
    capsys.readouterr()

    st_file = proj_dir / "programs" / "main.st"
    st_file.write_text(
        """PROGRAM Main
VAR
    RunCmd : BOOL := TRUE;
    CounterVal : INT := 0;
END_VAR
IF RunCmd THEN
    CounterVal := CounterVal + 1;
END_IF;
END_PROGRAM
""",
        encoding="utf-8",
    )

    rc = main(["check", "--project", str(proj_dir), "--json"])
    assert rc == EXIT_OK
    check_out = json.loads(capsys.readouterr().out)
    assert check_out["is_valid"] is True
    assert check_out["syntax_checked"] is True
    assert check_out["hardware_verified"] is False
    assert check_out["engineering_review_required"] is True

    rc = main(["build", "--project", str(proj_dir), "--json"])
    assert rc == EXIT_OK
    capsys.readouterr()
    ir_data = json.loads((proj_dir / "build" / "project_ir.json").read_text(encoding="utf-8"))
    assert ir_data["programs"][0]["compiled"] is True
    assert len(ir_data["programs"][0]["statements"]) == 1

    # Introduce ST syntax error and verify check + build return exit code 1 with line/col
    st_file.write_text(
        """PROGRAM Main
VAR
    RunCmd : BOOL := TRUE;
END_VAR
RunCmd := ;
END_PROGRAM
""",
        encoding="utf-8",
    )
    rc = main(["check", "--project", str(proj_dir), "--json"])
    assert rc == EXIT_VALIDATION_ERROR
    err_out = json.loads(capsys.readouterr().out)
    assert err_out["syntax_checked"] is False
    syn_errors = [
        d for d in err_out["diagnostics"] if d["severity"] == "error" and d["category"] == "syntax"
    ]
    assert len(syn_errors) >= 1
    assert syn_errors[0]["file"] == "programs/main.st"
    assert syn_errors[0]["line"] == 5
    assert syn_errors[0]["column"] is not None

    rc = main(["build", "--project", str(proj_dir), "--json"])
    assert rc == EXIT_VALIDATION_ERROR
    capsys.readouterr()


def test_cli_mixed_st_and_ladder_check_build_and_export(tmp_path: Path, capsys) -> None:
    proj_dir = tmp_path / "MixedLine"
    assert main(["init", "MixedLine", "--dir", str(proj_dir), "--json"]) == EXIT_OK
    capsys.readouterr()

    assert (
        main(
            [
                "program",
                "add",
                "Interlock",
                "--format",
                "ldsl",
                "--project",
                str(proj_dir),
                "--json",
            ]
        )
        == EXIT_OK
    )
    capsys.readouterr()

    ldsl_path = proj_dir / "programs" / "interlock.ldsl"
    ldsl_path.write_text(
        """PROGRAM Interlock
NETWORK 0 "Latch"
  BRANCH {
    | NO StartBtn
    | NO RunLatch
  }
  NC EStop
  OUT RunLatch
END_PROGRAM
""",
        encoding="utf-8",
    )

    rc = main(["check", "--project", str(proj_dir), "--json"])
    assert rc == EXIT_OK
    check_out = json.loads(capsys.readouterr().out)
    assert check_out["syntax_checked"] is True
    assert check_out["hardware_verified"] is False
    assert check_out["engineering_review_required"] is True

    rc = main(["build", "--project", str(proj_dir), "--json"])
    assert rc == EXIT_OK
    capsys.readouterr()
    ir_data = json.loads((proj_dir / "build" / "project_ir.json").read_text(encoding="utf-8"))
    assert len(ir_data["programs"]) == 2
    assert ir_data["programs"][1]["source_language"] == "ladder_dsl"
    assert ir_data["programs"][1]["networks"][0]["elements"][0]["element_type"] == "branch"

    manifest = json.loads((proj_dir / "build" / "build_manifest.json").read_text(encoding="utf-8"))
    assert manifest["executable_plc_code"] is False
    assert manifest["ispsoft_native"] is False

    # Invalid Ladder DSL returns exit code 1 with file/line/column
    ldsl_path.write_text(
        """PROGRAM Interlock
NETWORK 0 "Invalid Coil"
  OUT Y0
  NO X1
END_PROGRAM
""",
        encoding="utf-8",
    )
    rc = main(["check", "--project", str(proj_dir), "--json"])
    assert rc == EXIT_VALIDATION_ERROR
    err_out = json.loads(capsys.readouterr().out)
    assert err_out["syntax_checked"] is False
    syn_errors = [
        d for d in err_out["diagnostics"] if d["severity"] == "error" and d["category"] == "syntax"
    ]
    assert syn_errors[0]["file"] == "programs/interlock.ldsl"
    assert syn_errors[0]["line"] == 4
    assert syn_errors[0]["column"] is not None
