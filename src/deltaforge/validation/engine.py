"""Project, structural, hardware-compatibility, and safety validation."""

from __future__ import annotations

import json
from pathlib import Path

from deltaforge.hardware.base import HardwareProfile
from deltaforge.hardware.profiles import HardwareRegistry, get_default_registry
from deltaforge.hardware.validator import HardwareCompatibilityValidator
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
from deltaforge.ladder.parser import LadderParser
from deltaforge.models.diagnostics import (
    Diagnostic,
    DiagnosticCategory,
    DiagnosticReport,
    Severity,
)
from deltaforge.models.ir import CounterIR, TimerIR
from deltaforge.models.project import ProgramFormat, ProjectConfig
from deltaforge.project.manager import (
    PROJECT_DIRS,
    ProjectError,
    ProjectManager,
)
from deltaforge.st.parser import STParser


class ValidationEngine:
    """Validates DeltaForge project structure, files, hardware target, and safety rules."""

    def __init__(
        self,
        manager: ProjectManager | None = None,
        registry: HardwareRegistry | None = None,
        st_parser: STParser | None = None,
        ladder_parser: LadderParser | None = None,
        hardware_validator: HardwareCompatibilityValidator | None = None,
    ) -> None:
        self._registry = registry or get_default_registry()
        self._manager = manager or ProjectManager(registry=self._registry)
        self._st_parser = st_parser or STParser()
        self._ladder_parser = ladder_parser or LadderParser()
        self._hw_validator = hardware_validator or HardwareCompatibilityValidator()

    def validate_project(
        self,
        project_dir: Path | str,
        *,
        write_report: bool = False,
    ) -> DiagnosticReport:
        """Run all Milestone 1 checks on a DeltaForge project directory."""
        diagnostics: list[Diagnostic] = []
        root_candidate = Path(project_dir).resolve()

        try:
            root = self._manager.resolve_project_root(root_candidate)
        except ProjectError as exc:
            diagnostics.append(
                Diagnostic(
                    code="DF-PROJ-001",
                    message=str(exc),
                    severity=Severity.ERROR,
                    category=DiagnosticCategory.PROJECT,
                    file="project.json",
                    hint="Run 'deltaforge init <project_name>' or pass --project <dir>.",
                )
            )
            return DiagnosticReport(
                project_name=root_candidate.name,
                hardware_family="UNKNOWN",
                hardware_model="UNKNOWN",
                diagnostics=diagnostics,
                structure_valid=False,
                syntax_checked=False,
                hardware_verified=False,
            )

        manifest_path = root / "project.json"
        try:
            config = ProjectConfig.from_json(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            diagnostics.append(
                Diagnostic(
                    code="DF-PROJ-002",
                    message=f"Invalid project.json manifest: {exc}",
                    severity=Severity.ERROR,
                    category=DiagnosticCategory.PROJECT,
                    file="project.json",
                )
            )
            return DiagnosticReport(
                project_name=root.name,
                hardware_family="UNKNOWN",
                hardware_model="UNKNOWN",
                diagnostics=diagnostics,
                structure_valid=False,
                syntax_checked=False,
                hardware_verified=False,
            )

        # 1. Directory & AI-agent structure checks
        self._check_directories(root, diagnostics)
        if not (root / "AGENTS.md").is_file():
            diagnostics.append(
                Diagnostic(
                    code="DF-PROJ-005",
                    message="Missing AGENTS.md AI-agent instruction guide.",
                    severity=Severity.WARNING,
                    category=DiagnosticCategory.PROJECT,
                    file="AGENTS.md",
                    hint="AI coding agents rely on AGENTS.md for syntax and safety rules.",
                )
            )

        # 2. Program files, ST/Ladder syntax parsing, and execution order checks
        syntax_checked, parsed_ladders = self._check_programs(root, config, diagnostics)

        # 3. Variable symbol files checks
        declared_vars = self._check_variable_files(root, config, diagnostics)

        # 4. Hardware & instruction compatibility checks (strictly separated from syntax)
        (
            hardware_verified,
            instruction_verified,
            hw_status,
        ) = self._check_hardware(config, declared_vars, parsed_ladders, diagnostics)

        # 5. Safety & engineering review requirement
        diagnostics.append(
            Diagnostic(
                code="DF-SAFE-001",
                message=(
                    "Engineering review is required before physical deployment. "
                    "DeltaForge never performs automatic PLC downloads."
                ),
                severity=Severity.INFO,
                category=DiagnosticCategory.SAFETY,
            )
        )

        structure_valid = not any(
            d.severity == Severity.ERROR and d.category == DiagnosticCategory.PROJECT
            for d in diagnostics
        )

        report = DiagnosticReport(
            project_name=config.name,
            hardware_family=config.hardware.family,
            hardware_model=config.hardware.model,
            diagnostics=diagnostics,
            structure_valid=structure_valid,
            syntax_checked=syntax_checked,
            hardware_verified=hardware_verified,
            instruction_compatibility_verified=instruction_verified,
            hardware_verification_status=hw_status,
        )

        if write_report:
            reports_dir = root / "reports"
            reports_dir.mkdir(parents=True, exist_ok=True)
            (reports_dir / "validation_report.json").write_text(
                json.dumps(report.to_dict(), indent=2) + "\n",
                encoding="utf-8",
            )

        return report

    def _check_directories(self, root: Path, diagnostics: list[Diagnostic]) -> None:
        for dirname in PROJECT_DIRS:
            if not (root / dirname).is_dir():
                diagnostics.append(
                    Diagnostic(
                        code="DF-PROJ-003",
                        message=f"Required project directory '{dirname}/' is missing.",
                        severity=Severity.ERROR,
                        category=DiagnosticCategory.PROJECT,
                        file=dirname,
                        hint=f"Create '{dirname}/' in the project root.",
                    )
                )

    def _check_programs(
        self, root: Path, config: ProjectConfig, diagnostics: list[Diagnostic]
    ) -> tuple[bool, list[tuple[str, LadderProgramNode]]]:
        if not config.programs:
            diagnostics.append(
                Diagnostic(
                    code="DF-PROJ-006",
                    message="No programs registered in project.json.",
                    severity=Severity.WARNING,
                    category=DiagnosticCategory.PROJECT,
                    file="project.json",
                )
            )
            return False, []

        seen_names: set[str] = set()
        seen_orders: set[int] = set()
        st_parsed_ok = 0
        st_errors = 0
        ldsl_parsed_ok = 0
        ldsl_errors = 0
        parsed_ladders: list[tuple[str, LadderProgramNode]] = []

        for prog in config.programs:
            lower_name = prog.name.lower()
            if lower_name in seen_names:
                diagnostics.append(
                    Diagnostic(
                        code="DF-PROJ-007",
                        message=f"Duplicate program name '{prog.name}' in project.json.",
                        severity=Severity.ERROR,
                        category=DiagnosticCategory.PROJECT,
                        file="project.json",
                    )
                )
            seen_names.add(lower_name)

            if prog.execution_order in seen_orders:
                diagnostics.append(
                    Diagnostic(
                        code="DF-PROJ-008",
                        message=(
                            f"Duplicate execution_order {prog.execution_order} on "
                            f"program '{prog.name}'."
                        ),
                        severity=Severity.WARNING,
                        category=DiagnosticCategory.PROJECT,
                        file="project.json",
                    )
                )
            seen_orders.add(prog.execution_order)

            target_file = (root / prog.path).resolve()
            if not self._is_within(target_file, root):
                diagnostics.append(
                    Diagnostic(
                        code="DF-PROJ-009",
                        message=f"Program path '{prog.path}' escapes the project root.",
                        severity=Severity.ERROR,
                        category=DiagnosticCategory.PROJECT,
                        file=prog.path,
                    )
                )
                continue

            expected_ext = ".st" if prog.format == ProgramFormat.ST else ".ldsl"
            if target_file.suffix.lower() != expected_ext:
                diagnostics.append(
                    Diagnostic(
                        code="DF-PROJ-010",
                        message=(
                            f"Program '{prog.name}' has format '{prog.format.value}' "
                            f"but path '{prog.path}' does not end with '{expected_ext}'."
                        ),
                        severity=Severity.WARNING,
                        category=DiagnosticCategory.PROJECT,
                        file=prog.path,
                    )
                )

            if not target_file.is_file():
                diagnostics.append(
                    Diagnostic(
                        code="DF-PROJ-011",
                        message=f"Program file '{prog.path}' does not exist.",
                        severity=Severity.ERROR,
                        category=DiagnosticCategory.PROJECT,
                        file=prog.path,
                    )
                )
                if prog.format == ProgramFormat.ST:
                    st_errors += 1
                else:
                    ldsl_errors += 1
                continue

            try:
                text = target_file.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError) as exc:
                diagnostics.append(
                    Diagnostic(
                        code="DF-SYN-001",
                        message=f"Program file '{prog.path}' is not readable UTF-8: {exc}",
                        severity=Severity.ERROR,
                        category=DiagnosticCategory.SYNTAX,
                        file=prog.path,
                    )
                )
                if prog.format == ProgramFormat.ST:
                    st_errors += 1
                else:
                    ldsl_errors += 1
                continue

            if prog.format == ProgramFormat.ST:
                parse_result = self._st_parser.parse(text, file_path=prog.path)
                diagnostics.extend(parse_result.diagnostics)
                if parse_result.success:
                    st_parsed_ok += 1
                else:
                    st_errors += 1
            else:
                ld_result = self._ladder_parser.parse(text, file_path=prog.path)
                diagnostics.extend(ld_result.diagnostics)
                if ld_result.success and ld_result.program is not None:
                    ldsl_parsed_ok += 1
                    parsed_ladders.append((prog.path, ld_result.program))
                else:
                    ldsl_errors += 1

        total_ok = st_parsed_ok + ldsl_parsed_ok
        total_err = st_errors + ldsl_errors
        if total_ok > 0 and total_err == 0:
            diagnostics.append(
                Diagnostic(
                    code="DF-SYN-010",
                    message=(
                        f"Parsed {st_parsed_ok} Structured Text and {ldsl_parsed_ok} "
                        "Ladder DSL program(s) successfully (syntax validated only; "
                        "hardware compatibility and PLC compilation are separate)."
                    ),
                    severity=Severity.INFO,
                    category=DiagnosticCategory.SYNTAX,
                )
            )

        return (total_ok > 0 and total_err == 0), parsed_ladders

    def _check_variable_files(
        self, root: Path, config: ProjectConfig, diagnostics: list[Diagnostic]
    ) -> list[dict]:
        collected: list[dict] = []
        for rel_path in config.variable_files:
            var_path = (root / rel_path).resolve()
            if not self._is_within(var_path, root):
                diagnostics.append(
                    Diagnostic(
                        code="DF-PROJ-012",
                        message=f"Variable file '{rel_path}' escapes project root.",
                        severity=Severity.ERROR,
                        category=DiagnosticCategory.PROJECT,
                        file=rel_path,
                    )
                )
                continue
            if not var_path.is_file():
                diagnostics.append(
                    Diagnostic(
                        code="DF-PROJ-013",
                        message=f"Declared variable file '{rel_path}' is missing.",
                        severity=Severity.ERROR,
                        category=DiagnosticCategory.PROJECT,
                        file=rel_path,
                    )
                )
                continue

            try:
                data = json.loads(var_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                diagnostics.append(
                    Diagnostic(
                        code="DF-PROJ-014",
                        message=f"Invalid JSON in '{rel_path}': {exc}",
                        severity=Severity.ERROR,
                        category=DiagnosticCategory.PROJECT,
                        file=rel_path,
                    )
                )
                continue

            raw_vars = data.get("variables")
            if not isinstance(raw_vars, list):
                diagnostics.append(
                    Diagnostic(
                        code="DF-PROJ-015",
                        message=f"'{rel_path}' must contain a 'variables' JSON array.",
                        severity=Severity.ERROR,
                        category=DiagnosticCategory.PROJECT,
                        file=rel_path,
                    )
                )
                continue

            for idx, entry in enumerate(raw_vars):
                if not isinstance(entry, dict) or not entry.get("name") or not entry.get("data_type"):
                    diagnostics.append(
                        Diagnostic(
                            code="DF-PROJ-016",
                            message=(
                                f"Variable entry #{idx} in '{rel_path}' must define "
                                "'name' and 'data_type'."
                            ),
                            severity=Severity.ERROR,
                            category=DiagnosticCategory.PROJECT,
                            file=rel_path,
                        )
                    )
                    continue
                collected.append({"file": rel_path, **entry})

        return collected

    def _check_hardware(
        self,
        config: ProjectConfig,
        declared_vars: list[dict],
        parsed_ladders: list[tuple[str, LadderProgramNode]],
        diagnostics: list[Diagnostic],
    ) -> tuple[bool, bool, str]:
        try:
            profile = self._registry.get_profile(
                config.hardware.family, config.hardware.model
            )
        except ValueError as exc:
            diagnostics.append(
                Diagnostic(
                    code="DF-HW-000",
                    message=str(exc),
                    severity=Severity.ERROR,
                    category=DiagnosticCategory.HARDWARE,
                    file="project.json",
                    cpu_model=config.hardware.model,
                )
            )
            return False, False, "unsupported"

        hw_diags: list[Diagnostic] = []
        hw_diags.extend(self._hw_validator.validate_profile_status(profile))

        # Validate declared variables' physical device bindings
        for var in declared_vars:
            dev = var.get("device")
            if dev:
                if profile.is_unknown or not profile.profile_verified:
                    hw_diags.append(
                        Diagnostic(
                            code="DF-HW-003",
                            message=(
                                f"Variable '{var['name']}' binds physical device "
                                f"'{dev}', which cannot be range-checked against "
                                f"unverified target '{profile.model}'."
                            ),
                            severity=Severity.WARNING,
                            category=DiagnosticCategory.HARDWARE,
                            file=var.get("file"),
                            cpu_model=profile.model,
                        )
                    )
                else:
                    hw_diags.extend(
                        self._hw_validator.validate_device_address(
                            str(dev),
                            profile,
                            write_access=False,
                            bit_access=str(var.get("data_type", "")).upper() == "BOOL",
                            file_path=var.get("file"),
                        )
                    )

        # Validate Ladder AST devices, timers, counters, and instructions
        saw_instruction_or_tc = False
        for file_path, ladder_prog in parsed_ladders:
            for net in ladder_prog.networks:
                saw_instruction_or_tc |= self._validate_ladder_nodes(
                    net.elements,
                    profile=profile,
                    firmware=config.hardware.firmware,
                    file_path=file_path,
                    diagnostics=hw_diags,
                )

        diagnostics.extend(hw_diags)

        has_hw_error = any(d.severity == Severity.ERROR for d in hw_diags)
        unverified_codes = {
            "DF-HW-001",
            "DF-HW-002",
            "DF-HW-003",
            "DF-HW-004",
            "DF-HW-005",
            "DF-HW-201",
            "DF-HW-202",
            "DF-HW-206",
            "DF-HW-207",
            "DF-HW-302",
            "DF-HW-303",
        }
        has_unverified_warning = any(d.code in unverified_codes for d in hw_diags)

        hardware_verified = (
            profile.profile_verified
            and not profile.is_unknown
            and not has_hw_error
            and not has_unverified_warning
        )
        instruction_verified = (
            profile.profile_verified
            and not profile.is_unknown
            and not has_hw_error
            and not any(
                d.code
                in {
                    "DF-HW-201",
                    "DF-HW-202",
                    "DF-HW-203",
                    "DF-HW-204",
                    "DF-HW-205",
                    "DF-HW-206",
                    "DF-HW-207",
                    "DF-HW-301",
                    "DF-HW-302",
                    "DF-HW-303",
                }
                for d in hw_diags
            )
            and (saw_instruction_or_tc or bool(profile.supported_instructions))
        )

        if hardware_verified:
            cit = "; ".join(p.format_citation() for p in profile.provenance) or None
            diagnostics.append(
                Diagnostic(
                    code="DF-HW-010",
                    message=(
                        f"Hardware compatibility checks passed against verified CPU "
                        f"profile '{profile.model}'."
                    ),
                    severity=Severity.INFO,
                    category=DiagnosticCategory.HARDWARE,
                    file="hardware/target.json",
                    cpu_model=profile.model,
                    evidence=cit,
                )
            )

        return (
            hardware_verified,
            instruction_verified,
            profile.verification_status.value,
        )

    def _validate_ladder_nodes(
        self,
        nodes: list[LadderNode],
        *,
        profile: HardwareProfile,
        firmware: str,
        file_path: str,
        diagnostics: list[Diagnostic],
    ) -> bool:
        saw_inst = False
        for node in nodes:
            if isinstance(node, ContactNode):
                diagnostics.extend(
                    self._hw_validator.validate_device_address(
                        node.operand,
                        profile,
                        write_access=False,
                        bit_access=True,
                        file_path=file_path,
                        line=node.span.line,
                        column=node.span.column,
                    )
                )
            elif isinstance(node, CoilNode):
                diagnostics.extend(
                    self._hw_validator.validate_device_address(
                        node.operand,
                        profile,
                        write_access=True,
                        bit_access=True,
                        file_path=file_path,
                        line=node.span.line,
                        column=node.span.column,
                    )
                )
            elif isinstance(node, TimerNode):
                saw_inst = True
                diagnostics.extend(
                    self._hw_validator.validate_timer(
                        TimerIR(
                            device=node.device,
                            preset=node.preset,
                            timer_type=node.timer_type,
                        ),
                        profile,
                        file_path=file_path,
                        line=node.span.line,
                    )
                )
            elif isinstance(node, CounterNode):
                saw_inst = True
                diagnostics.extend(
                    self._hw_validator.validate_counter(
                        CounterIR(
                            device=node.device,
                            preset=node.preset,
                            counter_type=node.counter_type,
                            reset_operand=node.reset_operand,
                        ),
                        profile,
                        file_path=file_path,
                        line=node.span.line,
                    )
                )
            elif isinstance(node, InstructionNode):
                saw_inst = True
                diagnostics.extend(
                    self._hw_validator.validate_instruction(
                        node.mnemonic,
                        node.operands,
                        profile,
                        firmware=firmware,
                        file_path=file_path,
                        line=node.span.line,
                        column=node.span.column,
                    )
                )
            elif isinstance(node, BranchNode):
                for leg in node.legs:
                    saw_inst |= self._validate_ladder_nodes(
                        leg.elements,
                        profile=profile,
                        firmware=firmware,
                        file_path=file_path,
                        diagnostics=diagnostics,
                    )
        return saw_inst

    @staticmethod
    def _is_within(path: Path, parent: Path) -> bool:
        try:
            path.resolve().relative_to(parent.resolve())
            return True
        except ValueError:
            return False
