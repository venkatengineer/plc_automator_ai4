"""Project file templates including AGENTS.md and starter configurations."""

from __future__ import annotations

import json
from typing import Any

from deltaforge.hardware.base import HardwareProfile
from deltaforge.models.project import ProjectConfig


def render_agents_md(config: ProjectConfig, profile: HardwareProfile) -> str:
    """Generate AI-agent instructions (AGENTS.md) tailored to this project."""
    hw = config.hardware
    return f"""# AGENTS.md — DeltaForge AI Engineering Guide

This workspace is a **DeltaForge** PLC engineering project designed to be
inspected, edited, and validated by AI coding agents (including Google
Antigravity) using standard files and the `deltaforge` CLI.

## 1. Project Overview

- **Project Name:** `{config.name}`
- **Manufacturer Reference:** {hw.manufacturer}
- **ISPSoft Reference Version:** {hw.ispsoft_version}
- **Target Hardware Family:** `{hw.family}`
- **Target Hardware Model:** `{hw.model}`
- **Hardware Profile Verified:** `{str(profile.profile_verified).lower()}`

## 2. Directory Structure

- `project.json` — Master project manifest, hardware target, program execution order.
- `AGENTS.md` — Instructions and safety constraints for AI coding agents.
- `programs/` — PLC source files (`.st` for Structured Text, `.ldsl` for Ladder DSL).
- `variables/` — Variable and device symbol tables (`symbols.json`).
- `hardware/` — Hardware target metadata (`target.json`).
- `build/` — Generated Intermediate Representation (`project_ir.json`) and build manifests.
- `reports/` — Validation, build, and AI modification reports.

## 3. CLI Commands for Automation

Run these commands from the project root (or pass `--project <path>`):

```bash
deltaforge project info --json
deltaforge devices list --json
deltaforge check --json
deltaforge build --json
deltaforge export --json
```

Exit codes:
- `0` — Success (no errors; warnings/safety notices may still be present)
- `1` — Validation or build errors detected
- `2` — Invalid usage, missing project, or I/O error

## 4. Programming Conventions & Current Capabilities

- **Structured Text (`.st`):** Supported IEC 61131-3 ST subset (Milestone 2):
  - `PROGRAM ... END_PROGRAM` with `VAR ... END_VAR`
  - Basic types: `BOOL`, `BYTE`, `SINT`, `USINT`, `INT`, `UINT`, `DINT`, `UDINT`, `WORD`, `DWORD`, `REAL`, `LREAL`, `STRING`
  - Assignments (`:=`), `TRUE`/`FALSE`, parenthesized expressions, arithmetic (`+`, `-`, `*`, `/`, `MOD`), comparisons (`=`, `<>`, `<`, `<=`, `>`, `>=`), boolean/logical operators (`AND`, `OR`, `XOR`, `NOT`)
  - Control flow: `IF/THEN/ELSIF/ELSE/END_IF`, `CASE ... OF ... ELSE ... END_CASE`, `FOR ... TO ... BY ... DO ... END_FOR`, `WHILE ... DO ... END_WHILE`, `REPEAT ... UNTIL ... END_REPEAT`
  - Comments: `(* ... *)` and `// ...`
  - Unsupported in Milestone 2 (explicitly rejected): `VAR_INPUT`, `VAR_OUTPUT`, `VAR_IN_OUT`, `VAR_GLOBAL`, `FUNCTION`, `FUNCTION_BLOCK`, `ARRAY`, `STRUCT`, `TYPE`, `POINTER`, `REF_TO`, direct addressing (`%IX0.0`).
- **Ladder Logic DSL (`.ldsl`):** Supported Milestone 3 syntax (see `docs/LADDER_DSL.md`):
  - `PROGRAM ... END_PROGRAM` with ordered `NETWORK <index> ["<label>"]` blocks
  - Contacts: `NO <operand>`, `NC <operand>`
  - Series connections and parallel/nested `BRANCH {{ | ... | ... }}` blocks (minimum 2 non-empty paths)
  - Coils: `OUT <operand>`, `SET <operand>`, `RESET <operand>` (must follow contacts/input branches)
  - Timers/Counters: `TON`/`TOF <dev> PRESET <val>`, `CTU`/`CTD <dev> PRESET <val> [RESET_ON <op>]`
  - Instruction placeholders: `INSTR <MNEMONIC> [<arg> ...]`
  - Comments: `# ...` and `// ...`
  - Hardware-dependent devices, timers, counters, and `INSTR` placeholders are marked unverified until Milestone 5 CPU profiles are verified.
- **Variables (`variables/symbols.json`):** Declare symbolic variables and optional device bindings cleanly in JSON.

## 5. Hardware & Instruction Restrictions

- **Do NOT invent device ranges or unsupported instructions.**
- Current hardware target is `{hw.family}` / `{hw.model}` (`verified={profile.profile_verified}`).
- When hardware is `UNKNOWN` or an unverified family profile, do not assume specific `X`/`Y`/`M`/`D`/`T`/`C` address limits, octal vs decimal I/O numbering, or CPU-specific instruction availability.
- Never silently ignore unsupported instructions; flag them explicitly for engineering review.

## 6. Safety & ISPSoft Interoperability Rules

- **Never fabricate `.isp` binary/project files.** `deltaforge export` creates clearly labelled source bundles only until ISPSoft 3.24 interoperability is verified.
- **Never implement or attempt automatic PLC downloads.**
- **Never bypass emergency stops, hardwired safety relays, or safety interlocks.**
- **Do NOT claim that valid syntax or passing `deltaforge check` makes code safe for a physical machine.**
- All AI-generated or AI-modified PLC code requires qualified engineering review before deployment.
"""


def render_symbols_json() -> str:
    """Return initial variable/device symbol table JSON."""
    payload: dict[str, Any] = {
        "schema_version": "1.0",
        "notes": (
            "Project symbol and device declarations. Leave device null until "
            "the target Delta PLC hardware model and I/O map are confirmed."
        ),
        "variables": [],
    }
    return json.dumps(payload, indent=2) + "\n"


def render_starter_st(program_name: str = "Main") -> str:
    """Return a clean IEC 61131-3 Structured Text starter file."""
    return f"""(*
  Program: {program_name}
  Format: IEC 61131-3 Structured Text (.st)
  Note: Verify hardware target and I/O mapping before physical deployment.
*)

PROGRAM {program_name}
VAR
    (* Declare local variables here *)
END_VAR

(* Add program logic here *)

END_PROGRAM
"""


def render_starter_ldsl(program_name: str = "MainLadder") -> str:
    """Return a clean Ladder Logic DSL starter file."""
    return f"""# Program: {program_name}
# Format: DeltaForge Ladder DSL (.ldsl)
# Note: Verify hardware target and I/O mapping before physical deployment.

PROGRAM {program_name}

END_PROGRAM
"""
