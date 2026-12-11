# DeltaForge — AI-Assisted Delta PLC Programming IDE

**DeltaForge** is a modular desktop IDE and CLI for programming Delta Electronics PLCs (targeting ISPSoft 3.24 workflows and DVP / AS / AH architectures), engineered for both human controls engineers and AI coding agents such as Google Antigravity.

> **Safety Notice:** DeltaForge never performs automatic PLC downloads, never fabricates `.isp` project files, and strictly separates structural/syntax validation from hardware compatibility verification. Qualified engineering review is required before deploying any generated or edited logic to a physical machine.

## Current Status — Milestone 5: Evidence-Based Delta PLC Compatibility Layer

Implemented across Milestones 1–5:
- **Project Management:** Git-compatible workspaces (`project.json`, `AGENTS.md`, `programs/`, `variables/`, `hardware/`, `build/`, `reports/`).
- **Structured Text (ST) (`deltaforge.st`):** Lark parser, AST, lowering, highlighting, autocomplete, and diagnostics.
- **Ladder Logic DSL & Graphical Editor (`deltaforge.ladder`, `deltaforge.ui.ladder_*`):** Lark parser, topology validation, IR lowering, lossless IR->DSL serialization, PySide6 drafting canvas, `QUndoStack` Undo/Redo, properties panel, and bidirectional Text <-> Graphical synchronization.
- **Evidence-Based Delta Hardware Profiles (`deltaforge.hardware`):**
  - Explicit `UNKNOWN` and unverified family placeholders (`DVP-GENERIC-UNVERIFIED`, `AS-GENERIC-UNVERIFIED`, `AH-GENERIC-UNVERIFIED`).
  - Official-manual verified CPU profiles (`DVP14SS2`, `DVP16ES2`, `AS332T-A`) with provenance citations, addressing rules (`octal`, `decimal`, `module.bit`), read-only restrictions, instruction operand/firmware rules, and timer/counter specifications.
  - Catalog-only partially verified profile (`AHCPU530-EN`) keeping detailed device ranges and instructions explicitly unverified.
- **Validation, Build, Export & CLI (`deltaforge`):** Separates `structure_valid`, `syntax_checked`, `hardware_verified`, `instruction_compatibility_verified`, and `engineering_review_required`, emitting machine-readable `--json` diagnostics with documentation provenance.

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
5. **Milestone 5 (Complete):** Evidence-based Delta CPU profiles (`DVP14SS2`, `DVP16ES2`, `AS332T-A`, partial `AHCPU530-EN`), provenance metadata, addressing/range/instruction/timer/counter validation, and IDE target selector.
6. **Milestone 6 (Next):** End-to-end AI coding agent workflows, automated validation loops, and change review reports.
7. **Milestone 7:** ISPSoft 3.24 format investigation and verified import/export interoperability.
