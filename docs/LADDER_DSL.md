# DeltaForge Ladder Logic DSL (`.ldsl`) Specification

Version: Milestone 3 (v0.1)

The **DeltaForge Ladder Logic DSL (`.ldsl`)** is a human- and AI-readable text representation of PLC Ladder Logic designed to lower losslessly into the shared DeltaForge Intermediate Representation (`ProgramIR` / `NetworkIR`) and synchronize cleanly with a graphical Ladder editor in Milestone 4.

> **Important Engineering Notice:** `.ldsl` syntax validation confirms grammar and rung topology only. It does **not** verify Delta CPU device ranges, instruction availability, ISPSoft `.isp` export compatibility, or physical machine safety.

---

## 1. Program Structure

Every `.ldsl` file defines one `PROGRAM ... END_PROGRAM` block containing zero or more ordered `NETWORK` blocks:

```ldsl
# Single-line comment with '#'
// Single-line comment with '//'

PROGRAM ConveyorControl

NETWORK 0 "Start-Stop Seal-In"
  BRANCH {
    | NO StartBtn
    | NO MotorRun
  }
  NO StopNC
  NC EmergencyFault
  OUT MotorRun

END_PROGRAM
```

- `PROGRAM <Identifier>` opens the program unit.
- `END_PROGRAM` closes the program unit.
- `NETWORK <index> ["<optional label>"]` begins a numbered rung/network. Network indices must be unique non-negative integers within the program.

---

## 2. Supported Constructs

### Contacts
- **Normally Open (NO):** `NO <operand>`
- **Normally Closed (NC):** `NC <operand>`

Operands may be symbolic names (`StartBtn`, `SafetyOK`) or explicit device addresses (`X0`, `Y0`, `M10`, `D0.0`). Physical device bindings are flagged as hardware-unverified until Milestone 5 CPU profiles are verified.

### Series Connections
Elements listed sequentially within a `NETWORK` or within a `BRANCH` leg execute in series (left to right):

```ldsl
NETWORK 1 "Series Interlock"
  NO GuardClosed
  NC OverloadTrip
  NO StartCmd
  OUT DriveEnable
```

### Parallel Branches & Nested Branches
Use `BRANCH { ... }` with `|` to start each parallel leg. Branches must contain **at least 2 non-empty legs** and may be nested arbitrarily:

```ldsl
NETWORK 2 "Nested Branch Example"
  BRANCH {
    | NO AutoMode
      BRANCH {
        | NO SensorA
        | NO SensorB
      }
    | NO ManualJog  NC JogInhibit
  }
  OUT FeedValve
```

### Output Coils, SET, and RESET
- **Output Coil:** `OUT <operand>`
- **Latch (Set) Coil:** `SET <operand>`
- **Unlatch (Reset) Coil:** `RESET <operand>`

### Timers and Counters
- **On-Delay / Off-Delay Timers:**
  - `TON <device> PRESET <int_or_symbol>`
  - `TOF <device> PRESET <int_or_symbol>`
- **Up / Down Counters:**
  - `CTU <device> PRESET <int_or_symbol> [RESET_ON <operand>]`
  - `CTD <device> PRESET <int_or_symbol> [RESET_ON <operand>]`

> Note: Timer timebases and counter capacities are CPU-model dependent and are marked as **hardware-unverified** until Milestone 5.

### Generic Instruction Placeholders
Hardware-specific or extended PLC instructions can be represented explicitly without inventing Delta-specific semantics:

```ldsl
NETWORK 3 "Data Transfer Placeholder"
  NO TransferTrigger
  INSTR MOV D0 D10
```

`INSTR <MNEMONIC> [<operand_or_literal> ...]` lowers to `InstructionIR` and is explicitly marked as hardware-unverified.

### Comments
Both `# ...` and `// ...` single-line comments are supported and preserved in `ProgramIR.comments`.

---

## 3. Topology & Validation Rules

The Ladder DSL parser enforces standard rung topology:

1. **Non-empty Parallel Branches:** Every `BRANCH` must have at least 2 paths, and no path may be empty (`DF-SYN-105`).
2. **Valid Coil Placement:** Coils (`OUT`, `SET`, `RESET`) cannot precede input contacts (`NO`, `NC`) or input branches in the same series path, and cannot be placed inside an input branch that feeds downstream contacts (`DF-SYN-106`).
3. **Network Output Requirement:** Every `NETWORK` must contain at least one output (`OUT`, `SET`, `RESET`, `TON`, `TOF`, `CTU`, `CTD`, or `INSTR`) (`DF-SYN-107`).
4. **Unique Network Indices:** Duplicate `NETWORK` index numbers are rejected (`DF-SYN-108`).

---

## 4. Explicitly Unsupported Constructs (Milestone 3)

- Instruction List (IL) mnemonics (`LD`, `LDI`, `AND`, `ANI`, `OR`, `ORI`, `MPS`, `MRD`, `MPP`, `RST`)
- Rising/falling edge contacts (`LDP`, `LDF`, `RISING`, `FALLING`)
- IEC 61131-3 ST blocks (`VAR_INPUT`, `FUNCTION_BLOCK`, `IF`, `FOR`, `WHILE`, `CASE`)
- Jump/label/SFC constructs (`JMP`, `LBL`, `STEP`, `TRANSITION`)
- Multi-line `(* ... *)` block comments (use `#` or `//`)
- Native ISPSoft `.isp` binary generation or automatic PLC downloads
