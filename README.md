# DeltaForge — AI-Assisted Delta PLC Programming IDE

**DeltaForge** is a modular desktop IDE and CLI for programming Delta Electronics PLCs (targeting ISPSoft 3.24 workflows and DVP / AS / AH architectures), engineered for both human controls engineers and AI coding agents such as Google Antigravity.

> **Safety Notice:** DeltaForge never performs automatic PLC downloads, never fabricates `.isp` project files, and strictly separates structural/syntax validation from hardware compatibility verification. Qualified engineering review is required before deploying any generated or edited logic to a physical machine.

## Current Status — Milestone 4: Graphical Ladder Logic Editor

Implemented across Milestones 1–4:
- **Project Management:** Git-compatible workspaces (`project.json`, `AGENTS.md`, `programs/`, `variables/`, `hardware/`, `build/`, `reports/`).
- **Structured Text (ST) (`deltaforge.st`):** Lark parser, AST, lowering, highlighting, autocomplete, and diagnostics.
- **Ladder Logic DSL & Bidirectional Serializer (`deltaforge.ladder`):** Lark parser, topology validation, IR lowering, and lossless `ProgramIR`/`NetworkIR` -> `.ldsl` serialization (see [docs/LADDER_DSL.md](docs/LADDER_DSL.md)).
- **Graphical Ladder Logic Editor (`deltaforge.ui.ladder_*`):** PySide6 `QGraphicsScene`/`QGraphicsView` drafting canvas (power rails, rungs, NO/NC contacts, OUT/SET/RESET coils, parallel/nested branches, timers, counters, instruction blocks), `QUndoStack` Undo/Redo, properties inspector, and bidirectional synchronization with the Text Ladder DSL editor inside `.ldsl` tabs.
- **Shared IR Schema:** JSON-serializable `ProjectIR` / `ProgramIR` preserving ST statements and Ladder `NetworkIR` without flattening parallel branches.
- **Hardware Compatibility Layer:** Explicit `UNKNOWN` default profile plus unverified `DVP`, `AS`, and `AH` placeholders (zero fabricated device ranges).
- **Validation, Build, Export & CLI (`deltaforge`):** Machine-readable `--json` diagnostics, exit codes (`0`, `1`, `2`), non-executable IR builds (`build/project_ir.json`), and clearly labelled source bundles.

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
4. **Milestone 4 (Complete):** Bidirectional IR-to-DSL serializer, PySide6 graphical Ladder canvas, `QUndoStack` Undo/Redo, properties panel, and Text <-> Graphical synchronization.
5. **Milestone 5 (Next):** Verified Delta DVP/AS/AH CPU-model device ranges and instruction validation.
6. **Milestone 6:** End-to-end AI coding agent workflows and modification review reports.
7. **Milestone 7:** ISPSoft 3.24 format investigation and verified import/export interoperability.
