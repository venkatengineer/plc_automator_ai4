# DeltaForge Architecture

## Module Separation

```
src/deltaforge/
├── models/       # Pure dataclasses & JSON serialization (IR, ProjectConfig, Diagnostics)
├── st/           # IEC 61131-3 ST Lark grammar, AST nodes, parser, and ST-to-IR lowering
├── ladder/       # Ladder Logic DSL (.ldsl) Lark grammar, AST, topology validator, and IR lowering
├── hardware/     # Evidence-based Delta CPU profiles, provenance metadata, and device/instruction validator
├── project/      # Workspace creation, loading, saving, AGENTS.md & starter templates
├── validation/   # Structural, ST/Ladder syntax, schema, hardware-target, and safety diagnostics
├── export/       # Shared ProjectIR build & clearly labelled source bundle export
├── cli/          # CLI entrypoint sharing backend with the desktop IDE
└── ui/           # PySide6 desktop IDE (Explorer, ST/Ladder CodeEditor, Graphical Ladder Editor, Device Browser, Diagnostics)
```

## Design Principles

1. **Single Backend:** Both `deltaforge` CLI and `deltaforge-ide` call the same `ProjectManager`, `STParser`, `STToIRLowerer`, `ValidationEngine`, `HardwareRegistry`, and `SourceExporter`.
2. **Structured IR Without Forced Ladder Mapping:** `ProgramIR` keeps `networks` for Ladder programs and adds `statements`, `comments`, and `construct_support` for procedural ST programs without forcing ST control flow into `NetworkIR`.
3. **No Fabricated PLC Semantics:** When hardware is `UNKNOWN` or an unverified family placeholder, device ranges remain `None` (`verified=False`) and diagnostics explicitly report that hardware validation has not occurred.
4. **Syntax vs Hardware Separation:** `DiagnosticReport` tracks `structure_valid`, `syntax_checked`, `hardware_verified`, and `engineering_review_required` independently.
5. **Honest ISPSoft Interoperability:** Source exports produce readable source bundles and explicitly disclaim native `.isp` generation until verified in Milestone 7.
