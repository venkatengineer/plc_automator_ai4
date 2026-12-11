"""Build IR generation and ISPSoft-honest source bundle exporter."""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from deltaforge import __version__
from deltaforge.ladder.lowering import LadderToIRLowerer
from deltaforge.ladder.parser import LadderParser
from deltaforge.models.diagnostics import DiagnosticReport
from deltaforge.models.ir import ProgramIR, ProjectIR, SourceLanguage
from deltaforge.models.project import ProgramFormat, utc_now_iso
from deltaforge.project.manager import LoadedProject, ProjectManager
from deltaforge.st.lowering import STToIRLowerer
from deltaforge.st.parser import STParser
from deltaforge.validation.engine import ValidationEngine


ISPSOFT_INTEROP_NOTE = """# Delta ISPSoft 3.24 Interoperability Notice

This directory is a **DeltaForge Source Bundle**, NOT a native Delta ISPSoft
`.isp` project file.

- DeltaForge does **not** fabricate `.isp` binary/archive files.
- Native ISPSoft 3.24 import/export mechanisms require verification against
  official Delta Electronics documentation and real sample ISPSoft projects
  (scheduled for Milestone 7).
- Use the `.st`, `.ldsl`, `variables/symbols.json`, and `build/project_ir.json`
  files here for version control, code review, and manual entry or verified
  import workflows.
- Always perform qualified engineering review before downloading any logic to
  a physical PLC.
"""


@dataclass(slots=True)
class BuildResult:
    """Result of building a DeltaForge project into build/project_ir.json."""

    success: bool
    report: DiagnosticReport
    ir_path: Path | None = None
    manifest_path: Path | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "ir_path": str(self.ir_path) if self.ir_path else None,
            "manifest_path": str(self.manifest_path) if self.manifest_path else None,
            "validation": self.report.to_dict(),
        }


@dataclass(slots=True)
class ExportResult:
    """Result of exporting a clearly labelled DeltaForge source bundle."""

    success: bool
    export_dir: Path | None
    files: list[str] = field(default_factory=list)
    ispsoft_native: bool = False
    note: str = (
        "DeltaForge source bundle only (not a native ISPSoft .isp project)."
    )
    build_result: BuildResult | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "export_dir": str(self.export_dir) if self.export_dir else None,
            "ispsoft_native": self.ispsoft_native,
            "note": self.note,
            "files": list(self.files),
            "build": self.build_result.to_dict() if self.build_result else None,
        }


class SourceExporter:
    """Builds shared ProjectIR artifacts and exports source bundles."""

    def __init__(
        self,
        manager: ProjectManager | None = None,
        validator: ValidationEngine | None = None,
        st_parser: STParser | None = None,
        st_lowerer: STToIRLowerer | None = None,
        ladder_parser: LadderParser | None = None,
        ladder_lowerer: LadderToIRLowerer | None = None,
    ) -> None:
        self._manager = manager or ProjectManager()
        self._st_parser = st_parser or STParser()
        self._st_lowerer = st_lowerer or STToIRLowerer()
        self._ladder_parser = ladder_parser or LadderParser()
        self._ladder_lowerer = ladder_lowerer or LadderToIRLowerer()
        self._validator = validator or ValidationEngine(
            manager=self._manager,
            st_parser=self._st_parser,
            ladder_parser=self._ladder_parser,
        )

    def build_project(
        self, project_dir: Path | str, *, write_reports: bool = True
    ) -> BuildResult:
        """Validate a project and emit build/project_ir.json + build_manifest.json."""
        report = self._validator.validate_project(
            project_dir, write_report=write_reports
        )
        if not report.is_valid:
            return BuildResult(success=False, report=report)

        loaded = self._manager.load_project(project_dir)
        ir = self._assemble_project_ir(loaded)

        build_dir = loaded.root / "build"
        build_dir.mkdir(parents=True, exist_ok=True)

        ir_path = build_dir / "project_ir.json"
        ir_path.write_text(ir.to_json() + "\n", encoding="utf-8")

        manifest = {
            "deltaforge_version": __version__,
            "built_at": utc_now_iso(),
            "project_name": loaded.config.name,
            "hardware_family": loaded.config.hardware.family,
            "hardware_model": loaded.config.hardware.model,
            "hardware_verified": report.hardware_verified,
            "syntax_checked": report.syntax_checked,
            "executable_plc_code": False,
            "ispsoft_native": False,
            "program_count": len(ir.programs),
            "variable_count": len(ir.variables),
            "ir_file": "build/project_ir.json",
            "engineering_review_required": True,
            "notice": (
                "IR export is a structured intermediate representation, not "
                "executable PLC machine code."
            ),
        }
        manifest_path = build_dir / "build_manifest.json"
        manifest_path.write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )

        return BuildResult(
            success=True,
            report=report,
            ir_path=ir_path,
            manifest_path=manifest_path,
        )

    def export_source_bundle(
        self,
        project_dir: Path | str,
        output_dir: Path | str | None = None,
    ) -> ExportResult:
        """Export a clearly labelled source bundle (never fabricating .isp files)."""
        build_res = self.build_project(project_dir, write_reports=True)
        if not build_res.success:
            return ExportResult(
                success=False,
                export_dir=None,
                build_result=build_res,
            )

        loaded = self._manager.load_project(project_dir)
        dest = (
            Path(output_dir).resolve()
            if output_dir is not None
            else (loaded.root / "build" / "export_source_bundle").resolve()
        )
        dest.mkdir(parents=True, exist_ok=True)

        copied: list[str] = []
        for rel in ("project.json", "AGENTS.md", "hardware/target.json"):
            src = loaded.root / rel
            if src.is_file():
                target = dest / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, target)
                copied.append(rel)

        for prog in loaded.config.programs:
            src = loaded.root / prog.path
            if src.is_file():
                target = dest / prog.path
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, target)
                copied.append(prog.path)

        for var_rel in loaded.config.variable_files:
            src = loaded.root / var_rel
            if src.is_file():
                target = dest / var_rel
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, target)
                copied.append(var_rel)

        if build_res.ir_path and build_res.ir_path.is_file():
            ir_rel = "build/project_ir.json"
            target = dest / ir_rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(build_res.ir_path, target)
            copied.append(ir_rel)

        note_path = dest / "ISPSOFT_INTEROP_NOTE.md"
        note_path.write_text(ISPSOFT_INTEROP_NOTE, encoding="utf-8")
        copied.append("ISPSOFT_INTEROP_NOTE.md")

        export_manifest = {
            "export_type": "deltaforge_source_bundle",
            "ispsoft_native": False,
            "ispsoft_target_reference": loaded.config.hardware.ispsoft_version,
            "exported_at": utc_now_iso(),
            "project_name": loaded.config.name,
            "hardware_family": loaded.config.hardware.family,
            "hardware_model": loaded.config.hardware.model,
            "files": sorted(copied),
            "safety_notice": (
                "Source bundle only; not a native .isp file. Qualified engineering "
                "review required before physical PLC deployment."
            ),
        }
        manifest_path = dest / "EXPORT_MANIFEST.json"
        manifest_path.write_text(
            json.dumps(export_manifest, indent=2) + "\n", encoding="utf-8"
        )
        copied.append("EXPORT_MANIFEST.json")

        return ExportResult(
            success=True,
            export_dir=dest,
            files=sorted(copied),
            ispsoft_native=False,
            build_result=build_res,
        )

    def _assemble_project_ir(self, loaded: LoadedProject) -> ProjectIR:
        ordered_progs = sorted(
            [p for p in loaded.config.programs if p.enabled],
            key=lambda p: p.execution_order,
        )
        program_irs: list[ProgramIR] = []
        for prog in ordered_progs:
            if prog.format == ProgramFormat.ST:
                source_text = (loaded.root / prog.path).read_text(encoding="utf-8")
                parse_res = self._st_parser.parse(source_text, file_path=prog.path)
                if parse_res.program is not None and parse_res.success:
                    program_irs.append(
                        self._st_lowerer.lower_program(
                            parse_res.program,
                            source_path=prog.path,
                            execution_order=prog.execution_order,
                        )
                    )
                    continue
                program_irs.append(
                    ProgramIR(
                        name=prog.name,
                        source_language=SourceLanguage.ST,
                        source_path=prog.path,
                        execution_order=prog.execution_order,
                        compiled=False,
                    )
                )
            else:
                source_text = (loaded.root / prog.path).read_text(encoding="utf-8")
                ld_res = self._ladder_parser.parse(source_text, file_path=prog.path)
                if ld_res.program is not None and ld_res.success:
                    program_irs.append(
                        self._ladder_lowerer.lower_program(
                            ld_res.program,
                            source_path=prog.path,
                            execution_order=prog.execution_order,
                        )
                    )
                    continue
                program_irs.append(
                    ProgramIR(
                        name=prog.name,
                        source_language=SourceLanguage.LADDER_DSL,
                        source_path=prog.path,
                        execution_order=prog.execution_order,
                        compiled=False,
                    )
                )

        return ProjectIR(
            project_name=loaded.config.name,
            hardware_family=loaded.config.hardware.family,
            hardware_model=loaded.config.hardware.model,
            execution_order=[p.name for p in ordered_progs],
            variables=list(loaded.variables),
            programs=program_irs,
        )
