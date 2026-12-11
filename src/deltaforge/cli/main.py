"""DeltaForge CLI for engineers and AI coding agents."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Sequence

from deltaforge import __version__
from deltaforge.export.exporter import SourceExporter
from deltaforge.hardware.profiles import get_default_registry
from deltaforge.models.diagnostics import DiagnosticReport
from deltaforge.models.project import ProgramFormat
from deltaforge.project.manager import (
    ProjectError,
    ProjectManager,
    ProjectNotFoundError,
)
from deltaforge.validation.engine import ValidationEngine


EXIT_OK = 0
EXIT_VALIDATION_ERROR = 1
EXIT_USAGE_OR_IO_ERROR = 2


def _emit(payload: dict[str, Any], as_json: bool, text_lines: list[str]) -> None:
    if as_json:
        print(json.dumps(payload, indent=2))
    else:
        for line in text_lines:
            print(line)


def _format_report_lines(report: DiagnosticReport) -> list[str]:
    lines = [
        f"Project: {report.project_name}",
        f"Target:  {report.hardware_family} ({report.hardware_model}) "
        f"[status={report.hardware_verification_status}]",
        f"Status:  {'VALID' if report.is_valid else 'INVALID'} "
        f"(errors={report.error_count}, warnings={report.warning_count}, info={report.info_count})",
        f"Checks:  structure_valid={report.structure_valid}, "
        f"syntax_checked={report.syntax_checked}, "
        f"hardware_verified={report.hardware_verified}, "
        f"instruction_verified={report.instruction_compatibility_verified}",
    ]
    if report.diagnostics:
        lines.append("")
        for diag in report.diagnostics:
            loc = ""
            if diag.file:
                loc = f" [{diag.file}"
                if diag.line:
                    loc += f":{diag.line}"
                    if diag.column:
                        loc += f":{diag.column}"
                loc += "]"
            cpu = f" (CPU={diag.cpu_model})" if diag.cpu_model else ""
            lines.append(
                f"  {diag.severity.value.upper():7s} {diag.code} ({diag.category.value}){loc}{cpu}: {diag.message}"
            )
            if diag.evidence:
                lines.append(f"          evidence: {diag.evidence}")
            if diag.hint:
                lines.append(f"          hint: {diag.hint}")
    lines.append("")
    lines.append(f"Safety: {report.safety_notice}")
    return lines


def _cmd_init(args: argparse.Namespace, manager: ProjectManager) -> int:
    target_dir = (
        Path(args.dir).resolve()
        if args.dir
        else (Path.cwd() / args.project_name).resolve()
    )
    loaded = manager.init_project(
        target_dir,
        name=args.project_name,
        family=args.family,
        model=args.model,
        firmware=args.firmware,
        author=args.author,
        description=args.description,
        overwrite=args.overwrite,
    )
    payload = {
        "status": "created",
        "project_root": str(loaded.root),
        "project": loaded.config.to_dict(),
    }
    lines = [
        f"Created DeltaForge project '{loaded.config.name}' at {loaded.root}",
        f"Hardware target: {loaded.config.hardware.family} ({loaded.config.hardware.model})",
        f"AI guide:        {loaded.root / 'AGENTS.md'}",
    ]
    _emit(payload, args.json, lines)
    return EXIT_OK


def _cmd_project_info(args: argparse.Namespace, manager: ProjectManager) -> int:
    loaded = manager.load_project(args.project)
    payload = {
        "project_root": str(loaded.root),
        "project": loaded.config.to_dict(),
        "hardware_profile": loaded.hardware_profile.to_dict(),
        "variable_count": len(loaded.variables),
    }
    lines = [
        f"Project:     {loaded.config.name}",
        f"Root:        {loaded.root}",
        f"Schema:      {loaded.config.schema_version}",
        f"Hardware:    {loaded.config.hardware.family} / {loaded.config.hardware.model} "
        f"(verified={loaded.hardware_profile.profile_verified})",
        f"ISPSoft Ref: {loaded.config.hardware.ispsoft_version}",
        f"Programs ({len(loaded.config.programs)}):",
    ]
    for prog in sorted(loaded.config.programs, key=lambda p: p.execution_order):
        state = "enabled" if prog.enabled else "disabled"
        lines.append(
            f"  [{prog.execution_order}] {prog.name} ({prog.format.value}, {state}) -> {prog.path}"
        )
    lines.append(f"Variables:   {len(loaded.variables)} declared")
    _emit(payload, args.json, lines)
    return EXIT_OK


def _cmd_program_add(args: argparse.Namespace, manager: ProjectManager) -> int:
    fmt = ProgramFormat(args.format)
    ref = manager.add_program(
        args.project,
        args.name,
        fmt,
        description=args.description,
    )
    payload = {"status": "added", "program": ref.to_dict()}
    lines = [
        f"Added program '{ref.name}' ({ref.format.value}) at {ref.path} "
        f"[order={ref.execution_order}]"
    ]
    _emit(payload, args.json, lines)
    return EXIT_OK


def _cmd_devices_list(args: argparse.Namespace, manager: ProjectManager) -> int:
    registry = get_default_registry()
    profiles = registry.list_profiles()
    cpu_profiles = registry.list_cpu_profiles()

    project_target: dict[str, Any] | None = None
    declared_devices: list[dict[str, Any]] = []
    try:
        loaded = manager.load_project(args.project)
        project_target = loaded.config.hardware.to_dict()
        declared_devices = [v.to_dict() for v in loaded.variables]
    except ProjectNotFoundError:
        pass

    payload = {
        "project_target": project_target,
        "declared_variables": declared_devices,
        "available_profiles": [p.to_dict() for p in profiles],
        "cpu_profiles": [p.to_dict() for p in cpu_profiles],
    }

    lines: list[str] = []
    if project_target:
        lines.append(
            f"Active Project Target: {project_target['family']} ({project_target['model']}) "
            f"[verified={project_target['verified']}]"
        )
        lines.append(f"Declared Variables/Devices in Project: {len(declared_devices)}")
        for var in declared_devices:
            dev = var.get("device") or "unassigned"
            lines.append(f"  - {var['name']} : {var['data_type']} (device={dev})")
        lines.append("")

    lines.append("Registered Delta Family Profiles:")
    for prof in profiles:
        lines.append(
            f"  - {prof.family.value:7s} | model={prof.model} | status={prof.verification_status.value}"
        )

    lines.append("")
    lines.append("Registered Specific CPU Model Profiles:")
    for cpu in cpu_profiles:
        lines.append(
            f"  - {cpu.family.value:4s} | {cpu.model:12s} | status={cpu.verification_status.value} "
            f"| devices={len(cpu.device_classes)} | instructions={len(cpu.supported_instructions)}"
        )
    _emit(payload, args.json, lines)
    return EXIT_OK


def _cmd_check(args: argparse.Namespace, validator: ValidationEngine) -> int:
    report = validator.validate_project(args.project, write_report=not args.no_report)
    _emit(report.to_dict(), args.json, _format_report_lines(report))
    return EXIT_OK if report.is_valid else EXIT_VALIDATION_ERROR


def _cmd_build(args: argparse.Namespace, exporter: SourceExporter) -> int:
    result = exporter.build_project(args.project, write_reports=True)
    lines = _format_report_lines(result.report)
    if result.success and result.ir_path:
        lines.insert(
            0,
            f"IR build succeeded (intermediate representation only; not executable PLC code) -> {result.ir_path}",
        )
    else:
        lines.insert(0, "Build failed due to validation errors.")
    _emit(result.to_dict(), args.json, lines)
    return EXIT_OK if result.success else EXIT_VALIDATION_ERROR


def _cmd_export(args: argparse.Namespace, exporter: SourceExporter) -> int:
    result = exporter.export_source_bundle(args.project, output_dir=args.output)
    if result.success:
        lines = [
            f"Exported DeltaForge source bundle -> {result.export_dir}",
            f"Files ({len(result.files)}): {', '.join(result.files)}",
            f"Note: {result.note}",
        ]
    else:
        lines = ["Export aborted due to validation/build errors."]
        if result.build_result:
            lines.extend(_format_report_lines(result.build_result.report))
    _emit(result.to_dict(), args.json, lines)
    return EXIT_OK if result.success else EXIT_VALIDATION_ERROR


def _cmd_gui(args: argparse.Namespace) -> int:
    from deltaforge.ui.main_window import launch_ide

    return launch_ide(args.project)


def build_parser() -> argparse.ArgumentParser:
    """Construct the DeltaForge CLI argument parser."""
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--json",
        action="store_true",
        default=argparse.SUPPRESS,
        help="Emit machine-readable JSON output.",
    )

    project_opt = argparse.ArgumentParser(add_help=False)
    project_opt.add_argument(
        "--project",
        default=".",
        help="Path to DeltaForge project directory (default: current directory).",
    )

    parser = argparse.ArgumentParser(
        prog="deltaforge",
        description="DeltaForge — AI-assisted Delta PLC engineering CLI.",
        parents=[common],
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    parser.set_defaults(json=False)

    sub = parser.add_subparsers(dest="command", required=True)

    # deltaforge init
    p_init = sub.add_parser(
        "init",
        parents=[common],
        help="Initialize a new DeltaForge PLC project.",
    )
    p_init.add_argument("project_name", help="Name of the new PLC project.")
    p_init.add_argument(
        "--dir",
        default=None,
        help="Target directory (default: ./<project_name>).",
    )
    p_init.add_argument(
        "--family",
        default="UNKNOWN",
        choices=["UNKNOWN", "DVP", "AS", "AH"],
        help="Delta PLC hardware family (default: UNKNOWN).",
    )
    p_init.add_argument("--model", default=None, help="Optional CPU model (e.g. DVP14SS2, AS332T-A).")
    p_init.add_argument("--firmware", default="", help="Optional CPU firmware version.")
    p_init.add_argument("--author", default="", help="Project author.")
    p_init.add_argument("--description", default="", help="Project description.")
    p_init.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite existing project.json if present.",
    )

    # deltaforge project ...
    p_project = sub.add_parser(
        "project",
        parents=[common],
        help="Inspect or modify project metadata.",
    )
    project_sub = p_project.add_subparsers(dest="project_command", required=True)
    project_sub.add_parser(
        "info",
        parents=[common, project_opt],
        help="Show project configuration, hardware target, and programs.",
    )

    # deltaforge program ...
    p_program = sub.add_parser(
        "program",
        parents=[common],
        help="Manage PLC programs in the project.",
    )
    program_sub = p_program.add_subparsers(dest="program_command", required=True)
    p_prog_add = program_sub.add_parser(
        "add",
        parents=[common, project_opt],
        help="Create and register a new ST or Ladder DSL program.",
    )
    p_prog_add.add_argument("name", help="Program identifier (e.g. ConveyorControl).")
    p_prog_add.add_argument(
        "--format",
        choices=["st", "ldsl"],
        default="st",
        help="Program format (st or ldsl).",
    )
    p_prog_add.add_argument("--description", default="", help="Program description.")

    # deltaforge devices ...
    p_devices = sub.add_parser(
        "devices",
        parents=[common],
        help="Inspect Delta hardware profiles and project device declarations.",
    )
    devices_sub = p_devices.add_subparsers(dest="devices_command", required=True)
    devices_sub.add_parser(
        "list",
        parents=[common, project_opt],
        help="List hardware profiles and project variables/devices.",
    )

    # deltaforge check
    p_check = sub.add_parser(
        "check",
        parents=[common, project_opt],
        help="Validate project structure, files, hardware target, and safety rules.",
    )
    p_check.add_argument(
        "--no-report",
        action="store_true",
        help="Do not write reports/validation_report.json.",
    )

    # deltaforge build
    sub.add_parser(
        "build",
        parents=[common, project_opt],
        help="Validate project and emit build/project_ir.json.",
    )

    # deltaforge export
    p_export = sub.add_parser(
        "export",
        parents=[common, project_opt],
        help="Export a clearly labelled DeltaForge source bundle (not .isp).",
    )
    p_export.add_argument(
        "--output",
        default=None,
        help="Destination directory (default: build/export_source_bundle).",
    )

    # deltaforge gui
    p_gui = sub.add_parser(
        "gui",
        parents=[common],
        help="Launch the DeltaForge desktop IDE.",
    )
    p_gui.add_argument(
        "project",
        nargs="?",
        default=None,
        help="Optional project directory to open at startup.",
    )

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point returning a deterministic integer exit code."""
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else EXIT_USAGE_OR_IO_ERROR

    manager = ProjectManager()
    validator = ValidationEngine(manager=manager)
    exporter = SourceExporter(manager=manager, validator=validator)

    try:
        if args.command == "init":
            return _cmd_init(args, manager)
        if args.command == "project" and args.project_command == "info":
            return _cmd_project_info(args, manager)
        if args.command == "program" and args.program_command == "add":
            return _cmd_program_add(args, manager)
        if args.command == "devices" and args.devices_command == "list":
            return _cmd_devices_list(args, manager)
        if args.command == "check":
            return _cmd_check(args, validator)
        if args.command == "build":
            return _cmd_build(args, exporter)
        if args.command == "export":
            return _cmd_export(args, exporter)
        if args.command == "gui":
            return _cmd_gui(args)
        parser.print_help()
        return EXIT_USAGE_OR_IO_ERROR
    except (ProjectError, ValueError, OSError) as exc:
        if getattr(args, "json", False):
            print(
                json.dumps(
                    {
                        "error": str(exc),
                        "error_type": type(exc).__name__,
                    },
                    indent=2,
                )
            )
        else:
            print(f"Error: {exc}", file=sys.stderr)
        return EXIT_USAGE_OR_IO_ERROR


if __name__ == "__main__":
    raise SystemExit(main())
