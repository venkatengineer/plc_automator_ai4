# DeltaForge — AI-Assisted Delta PLC Programming IDE

**DeltaForge** is a modular desktop IDE and CLI for programming Delta Electronics PLCs (targeting ISPSoft 3.24 workflows and DVP / AS / AH architectures), engineered for both human controls engineers and AI coding agents such as Google Antigravity.

> **Safety Notice:** DeltaForge never performs automatic PLC downloads, never fabricates `.isp` project files, and strictly separates structural/syntax validation from hardware compatibility verification. Qualified engineering review is required before deploying any generated or edited logic to a physical machine.

## Current Status — Milestone 3: Ladder Logic DSL

Implemented across Milestones 1–3:
- **Project Management:** Git-compatible workspaces (`project.json`, `AGENTS.md`, `programs/`, `variables/`, `hardware/`, `build/`, `reports/`).
- **Structured Text (ST) Parser & AST (`deltaforge.st`):** Lark grammar, AST with source spans, and semantic checks for `PROGRAM`/`END_PROGRAM`, `VAR`/`END_VAR`, basic types, assignments, arithmetic/comparison/boolean expressions (`AND`, `OR`, `XOR`, `NOT`, `MOD`), `IF`/`ELSIF`/`ELSE`, `CASE`, `FOR`, `WHILE`, `REPEAT`/`UNTIL`, function calls, and `(* ... *)` / `//` comments.
- **Ladder Logic DSL (`deltaforge.ladder`):** Lark grammar, AST, topology validation, and IR lowering for `PROGRAM`/`END_PROGRAM`, ordered `NETWORK`s, `NO`/`NC` contacts, series connections, parallel/nested `BRANCH { | ... | ... }`, `OUT`/`SET`/`RESET` coils, `TON`/`TOF` timers, `CTU`/`CTD` counters, `INSTR` placeholders, and `#` / `//` comments (see [docs/LADDER_DSL.md](docs/LADDER_DSL.md)).
- **Shared IR Schema & Lowering:** JSON-serializable `ProjectIR` / `ProgramIR` preserving ST statements and Ladder `NetworkIR` (`ContactIR`, `CoilIR`, `BranchIR`, `TimerIR`, `CounterIR`, `InstructionIR`) plus `ConstructSupportIR`.
- **Hardware Compatibility Layer:** Explicit `UNKNOWN` default profile plus unverified `DVP`, `AS`, and `AH` architecture placeholders (zero fabricated device ranges).
- **Validation Engine:** Structural checks, `.st` and `.ldsl` grammar/topology parsing (`syntax_checked`), variable-schema checks, hardware-target checks (`hardware_verified` kept separate), and safety notices (`reports/validation_report.json`).
- **Source Exporter:** Build IR emission (`build/project_ir.json`, non-executable intermediate representation) and clearly labelled source bundle exports (`EXPORT_MANIFEST.json`, `ISPSOFT_INTEROP_NOTE.md`).
- **CLI (`deltaforge`):** Machine-readable `--json` diagnostics with file/line/column and predictable exit codes (`0`, `1`, `2`).
- **Desktop IDE (`deltaforge-ide`):** PySide6 workspace with Project Explorer, file-type-aware ST and Ladder DSL syntax highlighting, autocomplete, line numbers, auto-indentation, bracket matching, inline error indicators, and clickable Diagnostics navigation.

## Installation

Python 3.12+ is required.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip setuptools wheel
pip install -e ".[dev]"
```

## CLI Usage

```bash
# 1. Create a new DeltaForge PLC project (defaults to UNKNOWN target)
deltaforge init MyConveyorProject

# 2. Inspect project configuration and hardware target
cd MyConveyorProject
deltaforge project info
deltaforge project info --json

# 3. List registered Delta hardware profiles and project variables/devices
deltaforge devices list

# 4. Add a Structured Text (.st) or Ladder DSL (.ldsl) program
deltaforge program add SafetyInterlock --format ldsl

# 5. Validate project structure, schemas, hardware target, and safety notices
deltaforge check
deltaforge check --json

# 6. Build shared Project IR (build/project_ir.json)
deltaforge build

# 7. Export clearly labelled source bundle (not a native .isp file)
deltaforge export
```

### CLI Exit Codes
- `0`: Success (no errors; warnings/safety notices may still be present)
- `1`: Validation, build, or export errors detected
- `2`: Usage error, missing project, or I/O failure

## Desktop IDE Usage

Launch the desktop IDE (optionally passing a project directory):

```bash
deltaforge-ide
# or
deltaforge gui ./MyConveyorProject
```

## Running Automated Tests

```bash
pytest
```

## Milestone Roadmap

1. **Milestone 1 (Complete):** Project foundation, IR schema, hardware profile registry, validation engine, CLI, and PySide6 IDE shell.
2. **Milestone 2 (Complete):** Structured Text (ST) Lark grammar, AST, ST-to-IR lowering, syntax highlighting, autocomplete, error indicators, and CLI/IDE diagnostics.
3. **Milestone 3 (Complete):** Ladder Logic DSL grammar, Lark parser, topology validation, series/parallel/nested branches, SET/RESET, timers/counters, IR lowering, and `.ldsl` editor highlighting/autocomplete.
4. **Milestone 4 (Next):** Graphical Ladder Logic editor synchronized with the shared IR.
5. **Milestone 5:** Verified Delta DVP/AS/AH CPU-model device ranges and instruction validation.
6. **Milestone 6:** End-to-end AI coding agent workflows and modification review reports.
7. **Milestone 7:** ISPSoft 3.24 format investigation and verified import/export interoperability.
