"""Evidence-based hardware profile registry for Delta Electronics PLCs.

Only specifications directly verified against primary official Delta Electronics
manuals carry VerificationStatus.VERIFIED and profile_verified=True.
Unverified family placeholders and catalog-only profiles remain explicitly marked
UNVERIFIED or PARTIALLY_VERIFIED with range_min=None, range_max=None.
"""

from __future__ import annotations

from deltaforge.hardware.base import (
    AddressingFormat,
    CounterSpec,
    DeviceClassSpec,
    HardwareFamily,
    HardwareProfile,
    InstructionSpec,
    OperandConstraint,
    ProvenanceRecord,
    SpecialDeviceRule,
    TimerSpec,
    VerificationStatus,
)


# ---------------------------------------------------------------------------
# Official Delta Documentation Provenance Records
# ---------------------------------------------------------------------------

_DVP_PM_URL = (
    "https://www.kalatec.com.br/wp-content/uploads/2019/07/"
    "Delta_DVP-ES2_EX2_SS2_SA2_SX2_SE-Program_O_EN_20120701.pdf"
)
_DVP_PM_TITLE = "Delta DVP-ES2/EX2/SS2/SA2/SX2/SE Operation Manual - Programming"
_DVP_PM_REV = "3rd Edition (2012/07/01)"

_AS_PM_URL = (
    "https://www.kalatec.com.br/wp-content/uploads/2019/07/"
    "manual-de-Programacaodo-AS300.pdf"
)
_AS_PM_TITLE = "Delta AS Series Programming Manual (AS-0249720-01)"
_AS_PM_REV = "Version 1 (2016/11/30)"

_AH_CAT_URL = (
    "https://www.deltaww.com/IA/downloadcenter/catalogue/3.Control/AH/"
    "DELTA_IA-PLC_AH_C_EN_20210811.pdf"
)
_AH_CAT_TITLE = "Delta Hot Swappable Mid-range PLC AH Series Catalog"
_AH_CAT_REV = "2021/08/11"


def _dvp_prov(section: str, models: tuple[str, ...]) -> ProvenanceRecord:
    return ProvenanceRecord(
        source_title=_DVP_PM_TITLE,
        source_ref=_DVP_PM_URL,
        revision=_DVP_PM_REV,
        section=section,
        applicable_models=models,
        status=VerificationStatus.VERIFIED,
    )


def _as_prov(section: str, models: tuple[str, ...]) -> ProvenanceRecord:
    return ProvenanceRecord(
        source_title=_AS_PM_TITLE,
        source_ref=_AS_PM_URL,
        revision=_AS_PM_REV,
        section=section,
        applicable_models=models,
        status=VerificationStatus.VERIFIED,
    )


def _ah_cat_prov(section: str, models: tuple[str, ...]) -> ProvenanceRecord:
    return ProvenanceRecord(
        source_title=_AH_CAT_TITLE,
        source_ref=_AH_CAT_URL,
        revision=_AH_CAT_REV,
        section=section,
        applicable_models=models,
        status=VerificationStatus.PARTIALLY_VERIFIED,
    )


# ---------------------------------------------------------------------------
# Generic / Unknown Placeholders (Never Treated as Verified CPU Profiles)
# ---------------------------------------------------------------------------

UNKNOWN_PROFILE = HardwareProfile(
    family=HardwareFamily.UNKNOWN,
    model="UNKNOWN",
    profile_verified=False,
    verification_status=VerificationStatus.UNKNOWN,
    is_generic_placeholder=True,
    description=(
        "Explicit UNKNOWN PLC target. Use this profile until the physical "
        "Delta PLC family and CPU model are confirmed."
    ),
    restrictions=(
        "Hardware device ranges are unknown and cannot be verified.",
        "Instruction availability cannot be verified against a target CPU.",
        "Do not assume DVP, AS, or AH addressing conventions.",
    ),
)

DVP_FAMILY_PROFILE = HardwareProfile(
    family=HardwareFamily.DVP,
    model="DVP-GENERIC-UNVERIFIED",
    profile_verified=False,
    verification_status=VerificationStatus.UNVERIFIED,
    is_generic_placeholder=True,
    description=(
        "Broad Delta DVP family placeholder. Select an exact verified CPU model "
        "(e.g., DVP14SS2 or DVP16ES2) for range and instruction checking."
    ),
    data_types=("BOOL", "INT", "DINT", "WORD", "DWORD", "REAL"),
    device_classes=(
        DeviceClassSpec(
            prefix="X",
            name="External Input",
            description="Discrete input points (CPU-model dependent).",
            numbering_base="family-dependent (verify CPU manual)",
            verified=False,
        ),
        DeviceClassSpec(
            prefix="Y",
            name="External Output",
            description="Discrete output points (CPU-model dependent).",
            numbering_base="family-dependent (verify CPU manual)",
            verified=False,
        ),
        DeviceClassSpec(
            prefix="M",
            name="Auxiliary Relay",
            description="Internal bit relays (CPU-model dependent).",
            verified=False,
        ),
        DeviceClassSpec(
            prefix="D",
            name="Data Register",
            description="16-bit data registers (CPU-model dependent).",
            verified=False,
        ),
        DeviceClassSpec(
            prefix="T",
            name="Timer",
            description="Timer devices (CPU-model dependent).",
            verified=False,
        ),
        DeviceClassSpec(
            prefix="C",
            name="Counter",
            description="Counter devices (CPU-model dependent).",
            verified=False,
        ),
    ),
    restrictions=(
        "Broad family placeholder is unverified; select an exact DVP CPU model.",
    ),
)

AS_FAMILY_PROFILE = HardwareProfile(
    family=HardwareFamily.AS,
    model="AS-GENERIC-UNVERIFIED",
    profile_verified=False,
    verification_status=VerificationStatus.UNVERIFIED,
    is_generic_placeholder=True,
    description=(
        "Broad Delta AS family placeholder. Select an exact verified CPU model "
        "(e.g., AS332T-A) for device and instruction validation."
    ),
    data_types=("BOOL", "INT", "DINT", "UINT", "UDINT", "WORD", "DWORD", "REAL", "STRING"),
    device_classes=(
        DeviceClassSpec(
            prefix="X",
            name="External Input",
            description="Digital input points (CPU/module configuration dependent).",
            verified=False,
        ),
        DeviceClassSpec(
            prefix="Y",
            name="External Output",
            description="Digital output points (CPU/module configuration dependent).",
            verified=False,
        ),
        DeviceClassSpec(
            prefix="M",
            name="Auxiliary Relay",
            description="Internal auxiliary bit devices (model dependent).",
            verified=False,
        ),
        DeviceClassSpec(
            prefix="D",
            name="Data Register",
            description="Data register memory (model dependent).",
            verified=False,
        ),
        DeviceClassSpec(
            prefix="T",
            name="Timer",
            description="Timer devices (model dependent).",
            verified=False,
        ),
        DeviceClassSpec(
            prefix="C",
            name="Counter",
            description="Counter devices (model dependent).",
            verified=False,
        ),
    ),
    restrictions=(
        "Broad family placeholder is unverified; select an exact AS CPU model.",
    ),
)

AH_FAMILY_PROFILE = HardwareProfile(
    family=HardwareFamily.AH,
    model="AH-GENERIC-UNVERIFIED",
    profile_verified=False,
    verification_status=VerificationStatus.UNVERIFIED,
    is_generic_placeholder=True,
    description=(
        "Broad Delta AH modular family placeholder. Detailed AH programming "
        "manual tables are not yet loaded; AH profiles remain unverified/partial."
    ),
    data_types=("BOOL", "INT", "DINT", "UINT", "UDINT", "WORD", "DWORD", "REAL", "STRING"),
    device_classes=(
        DeviceClassSpec(
            prefix="X",
            name="External Input",
            description="Modular input addresses (rack/slot configuration dependent).",
            verified=False,
        ),
        DeviceClassSpec(
            prefix="Y",
            name="External Output",
            description="Modular output addresses (rack/slot configuration dependent).",
            verified=False,
        ),
        DeviceClassSpec(
            prefix="M",
            name="Auxiliary Relay",
            description="Internal bit memory (CPU dependent).",
            verified=False,
        ),
        DeviceClassSpec(
            prefix="D",
            name="Data Register",
            description="Data register memory (CPU dependent).",
            verified=False,
        ),
        DeviceClassSpec(
            prefix="T",
            name="Timer",
            description="Timer devices (CPU dependent).",
            verified=False,
        ),
        DeviceClassSpec(
            prefix="C",
            name="Counter",
            description="Counter devices (CPU dependent).",
            verified=False,
        ),
    ),
    restrictions=(
        "AH500 Programming Manual not verified; device ranges and instructions are unverified.",
    ),
)


# ---------------------------------------------------------------------------
# Verified CPU Model Profiles (DVP14SS2, DVP16ES2, AS332T-A)
# ---------------------------------------------------------------------------

def _build_dvp_instructions(
    models: tuple[str, ...], *, dcmpt_min_fw: str
) -> tuple[InstructionSpec, ...]:
    src_prefixes = ("D", "T", "C", "E", "F", "X", "Y", "M", "S", "K", "H")
    dst_prefixes = ("D", "T", "C", "E", "F", "Y", "M", "S")
    return (
        InstructionSpec(
            mnemonic="MOV",
            description="16-bit data move (API 12): S -> D.",
            verified=True,
            min_operands=2,
            max_operands=2,
            operand_constraints=(
                OperandConstraint(
                    role="S",
                    allowed_prefixes=src_prefixes,
                    allow_constants=True,
                    constant_prefixes=("K", "H"),
                    constant_min=-32768,
                    constant_max=32767,
                ),
                OperandConstraint(
                    role="D",
                    allowed_prefixes=dst_prefixes,
                    allow_constants=False,
                    writable_required=True,
                ),
            ),
            applicable_models=models,
            verification_status=VerificationStatus.VERIFIED,
            provenance=_dvp_prov("Chapter 3.8, API 12 (MOV), p. 3-34", models),
        ),
        InstructionSpec(
            mnemonic="DMOV",
            description="32-bit data move (API 12): S -> D.",
            verified=True,
            min_operands=2,
            max_operands=2,
            operand_constraints=(
                OperandConstraint(
                    role="S",
                    allowed_prefixes=src_prefixes,
                    allow_constants=True,
                    constant_prefixes=("K", "H"),
                    constant_min=-2147483648,
                    constant_max=2147483647,
                ),
                OperandConstraint(
                    role="D",
                    allowed_prefixes=dst_prefixes,
                    allow_constants=False,
                    writable_required=True,
                ),
            ),
            applicable_models=models,
            verification_status=VerificationStatus.VERIFIED,
            provenance=_dvp_prov("Chapter 3.8, API 12 (DMOV), p. 3-34", models),
        ),
        InstructionSpec(
            mnemonic="ADD",
            description="16-bit binary addition (API 20): S1 + S2 -> D.",
            verified=True,
            min_operands=3,
            max_operands=3,
            operand_constraints=(
                OperandConstraint(
                    role="S1",
                    allowed_prefixes=src_prefixes,
                    allow_constants=True,
                    constant_prefixes=("K", "H"),
                    constant_min=-32768,
                    constant_max=32767,
                ),
                OperandConstraint(
                    role="S2",
                    allowed_prefixes=src_prefixes,
                    allow_constants=True,
                    constant_prefixes=("K", "H"),
                    constant_min=-32768,
                    constant_max=32767,
                ),
                OperandConstraint(
                    role="D",
                    allowed_prefixes=dst_prefixes,
                    allow_constants=False,
                    writable_required=True,
                ),
            ),
            applicable_models=models,
            verification_status=VerificationStatus.VERIFIED,
            provenance=_dvp_prov("Chapter 3.8, API 20 (ADD), p. 3-75", models),
        ),
        InstructionSpec(
            mnemonic="CMPT",
            description="16-bit compare table (API 224): S1, S2, n, D.",
            verified=True,
            min_operands=4,
            max_operands=4,
            operand_constraints=(
                OperandConstraint(role="S1", allowed_prefixes=("T", "C", "D")),
                OperandConstraint(role="S2", allowed_prefixes=("T", "C", "D")),
                OperandConstraint(
                    role="n",
                    allowed_prefixes=("D", "K", "H"),
                    allow_constants=True,
                    constant_prefixes=("K", "H"),
                    constant_min=1,
                    constant_max=16,
                ),
                OperandConstraint(
                    role="D",
                    allowed_prefixes=("D", "M", "Y", "S"),
                    allow_constants=False,
                    writable_required=True,
                ),
            ),
            applicable_models=models,
            verification_status=VerificationStatus.VERIFIED,
            provenance=_dvp_prov("Chapter 3.8, API 224 (CMPT), p. 3-459..3-460", models),
        ),
        InstructionSpec(
            mnemonic="DCMPT",
            description="32-bit compare table (API 224): requires model minimum firmware.",
            verified=True,
            min_operands=4,
            max_operands=4,
            operand_constraints=(
                OperandConstraint(role="S1", allowed_prefixes=("T", "C", "D")),
                OperandConstraint(role="S2", allowed_prefixes=("T", "C", "D")),
                OperandConstraint(
                    role="n",
                    allowed_prefixes=("D", "K", "H"),
                    allow_constants=True,
                    constant_prefixes=("K", "H"),
                ),
                OperandConstraint(
                    role="D",
                    allowed_prefixes=("D", "M", "Y", "S"),
                    allow_constants=False,
                    writable_required=True,
                ),
            ),
            applicable_models=models,
            min_firmware=dcmpt_min_fw,
            verification_status=VerificationStatus.VERIFIED,
            provenance=_dvp_prov("Chapter 3.8, API 224 (DCMPT), p. 3-460", models),
        ),
        InstructionSpec(
            mnemonic="TMR",
            description="16-bit timer instruction: TMR T_dev Preset.",
            verified=True,
            min_operands=2,
            max_operands=2,
            operand_constraints=(
                OperandConstraint(role="S1", allowed_prefixes=("T",), writable_required=True),
                OperandConstraint(
                    role="S2",
                    allowed_prefixes=("D", "K"),
                    allow_constants=True,
                    constant_prefixes=("K",),
                    constant_min=0,
                    constant_max=32767,
                ),
            ),
            applicable_models=models,
            verification_status=VerificationStatus.VERIFIED,
            provenance=_dvp_prov("Section 2.10 & Chapter 3.1, pp. 2-30, 3-2", models),
        ),
        InstructionSpec(
            mnemonic="CNT",
            description="16-bit up counter instruction: CNT C_dev Preset.",
            verified=True,
            min_operands=2,
            max_operands=2,
            operand_constraints=(
                OperandConstraint(role="S1", allowed_prefixes=("C",), writable_required=True),
                OperandConstraint(
                    role="S2",
                    allowed_prefixes=("D", "K"),
                    allow_constants=True,
                    constant_prefixes=("K",),
                    constant_min=0,
                    constant_max=32767,
                ),
            ),
            applicable_models=models,
            verification_status=VerificationStatus.VERIFIED,
            provenance=_dvp_prov("Section 2.11 & Chapter 3.1, pp. 2-31, 3-2", models),
        ),
        InstructionSpec(
            mnemonic="RST",
            description="Reset bit coil or clear register/timer/counter.",
            verified=True,
            min_operands=1,
            max_operands=1,
            operand_constraints=(
                OperandConstraint(
                    role="D",
                    allowed_prefixes=("Y", "M", "S", "T", "C", "D", "E", "F"),
                    writable_required=True,
                ),
            ),
            applicable_models=models,
            verification_status=VerificationStatus.VERIFIED,
            provenance=_dvp_prov("Chapter 3.1 (RST), p. 3-1", models),
        ),
    )


def _build_dvp_cpu(
    *,
    model: str,
    section_ref: str,
    d_max: int,
    d_notes: str,
    dcmpt_min_fw: str,
    fw_notes: str,
) -> HardwareProfile:
    models = (model,)
    m_ro_rule = SpecialDeviceRule(
        prefix="M",
        range_min=1000,
        range_max=1001,
        access="R",
        note="M1000/M1001 are read-only RUN monitor flags.",
        provenance=_dvp_prov("Section 2.8 Special M Relay table, p. 2-17", models),
    )
    return HardwareProfile(
        family=HardwareFamily.DVP,
        model=model,
        profile_verified=True,
        verification_status=VerificationStatus.VERIFIED,
        is_generic_placeholder=False,
        description=(
            f"Verified Delta {model} profile from official DVP Operation Manual "
            "(Programming). Octal X/Y addressing; decimal M/S/D/T/C addressing."
        ),
        firmware_notes=fw_notes,
        supported_firmware_examples=(dcmpt_min_fw,),
        data_types=("BOOL", "INT", "DINT", "WORD", "DWORD", "REAL"),
        device_classes=(
            DeviceClassSpec(
                prefix="X",
                name="External Input",
                description="External discrete inputs (octal X0..X377; read-only).",
                numbering_base="octal",
                addressing_format=AddressingFormat.OCTAL,
                range_min=0,
                range_max=0o377,
                writable=False,
                verified=True,
                verification_status=VerificationStatus.VERIFIED,
                notes="Octal digits 0-7 only; max 256 points with expansion.",
                provenance=_dvp_prov(section_ref, models),
            ),
            DeviceClassSpec(
                prefix="Y",
                name="External Output",
                description="External discrete outputs (octal Y0..Y377).",
                numbering_base="octal",
                addressing_format=AddressingFormat.OCTAL,
                range_min=0,
                range_max=0o377,
                writable=True,
                verified=True,
                verification_status=VerificationStatus.VERIFIED,
                notes="Octal digits 0-7 only; max 256 points with expansion.",
                provenance=_dvp_prov(section_ref, models),
            ),
            DeviceClassSpec(
                prefix="M",
                name="Auxiliary Relay",
                description="Internal auxiliary relays (M0..M4095, incl. M1000..M1999 Special M).",
                numbering_base="decimal",
                addressing_format=AddressingFormat.DECIMAL,
                range_min=0,
                range_max=4095,
                writable=True,
                read_only_ranges=(m_ro_rule,),
                verified=True,
                verification_status=VerificationStatus.VERIFIED,
                provenance=_dvp_prov(section_ref, models),
            ),
            DeviceClassSpec(
                prefix="S",
                name="Step Point",
                description="Step ladder state relays (S0..S1023).",
                numbering_base="decimal",
                addressing_format=AddressingFormat.DECIMAL,
                range_min=0,
                range_max=1023,
                writable=True,
                verified=True,
                verification_status=VerificationStatus.VERIFIED,
                provenance=_dvp_prov(section_ref, models),
            ),
            DeviceClassSpec(
                prefix="D",
                name="Data Register",
                description=f"16-bit data registers (D0..D{d_max}).",
                numbering_base="decimal",
                addressing_format=AddressingFormat.DECIMAL,
                range_min=0,
                range_max=d_max,
                writable=True,
                verified=True,
                verification_status=VerificationStatus.VERIFIED,
                notes=d_notes,
                provenance=_dvp_prov(section_ref, models),
            ),
            DeviceClassSpec(
                prefix="T",
                name="Timer",
                description="Timer coils and 16-bit current values (T0..T255).",
                numbering_base="decimal",
                addressing_format=AddressingFormat.DECIMAL,
                range_min=0,
                range_max=255,
                writable=True,
                verified=True,
                verification_status=VerificationStatus.VERIFIED,
                provenance=_dvp_prov(section_ref, models),
            ),
            DeviceClassSpec(
                prefix="C",
                name="Counter",
                description="16-bit (C0..C199) and 32-bit/HSC (C200..C254) counters.",
                numbering_base="decimal",
                addressing_format=AddressingFormat.DECIMAL,
                range_min=0,
                range_max=254,
                writable=True,
                verified=True,
                verification_status=VerificationStatus.VERIFIED,
                provenance=_dvp_prov(section_ref, models),
            ),
        ),
        supported_instructions=_build_dvp_instructions(
            models, dcmpt_min_fw=dcmpt_min_fw
        ),
        timer_specs=(
            TimerSpec(
                instruction="TMR",
                device_prefix="T",
                range_min=0,
                range_max=255,
                preset_min=0,
                preset_max=32767,
                allowed_preset_prefixes=("K", "D"),
                verification_status=VerificationStatus.VERIFIED,
                provenance=_dvp_prov("Sections 2.2 & 2.10, pp. 2-5, 2-30", models),
                notes="Preset is decimal K0..K32767 or D register. General/subroutine/accumulative ranges differ in timebase.",
            ),
        ),
        counter_specs=(
            CounterSpec(
                instruction="CNT",
                device_prefix="C",
                range_min=0,
                range_max=199,
                preset_min=0,
                preset_max=32767,
                allowed_preset_prefixes=("K", "D"),
                reset_instruction="RST",
                supports_inline_reset=False,
                verification_status=VerificationStatus.VERIFIED,
                provenance=_dvp_prov("Section 2.11, pp. 2-31..2-32", models),
                notes="16-bit up counter C0..C199; reset via separate RST instruction.",
            ),
            CounterSpec(
                instruction="DCNT",
                device_prefix="C",
                range_min=200,
                range_max=254,
                preset_min=-2147483648,
                preset_max=2147483647,
                allowed_preset_prefixes=("K", "D"),
                reset_instruction="RST",
                supports_inline_reset=False,
                verification_status=VerificationStatus.VERIFIED,
                provenance=_dvp_prov("Section 2.11, pp. 2-31..2-32", models),
                notes="32-bit up/down and high-speed counters C200..C254.",
            ),
        ),
        restrictions=(
            "X and Y inputs/outputs use octal numbering (digits 0..7 only).",
            "X inputs are read-only and cannot be driven as coils or instruction destinations.",
            f"DCMPT (32-bit compare table) requires firmware >= {dcmpt_min_fw}.",
            "Onboard base I/O count depends on physical module; X0..X377/Y0..Y377 assumes expansion.",
        ),
        provenance=(
            _dvp_prov(section_ref, models),
            _dvp_prov("Sections 2.10 & 2.11 (Timers & Counters), pp. 2-30..2-32", models),
            _dvp_prov("Chapter 3.8 (Instruction Set), pp. 3-34, 3-75, 3-460", models),
        ),
    )


DVP14SS2_PROFILE = _build_dvp_cpu(
    model="DVP14SS2",
    section_ref="Section 2.2 SS2 Memory Map, pp. 2-5..2-6",
    d_max=4999,
    d_notes="D0..D4999 (5000 words); D1000..D1999 Special D.",
    dcmpt_min_fw="2.8",
    fw_notes="32-bit DCMPT and comparison condition setting require DVP-SS2 firmware >= 2.8.",
)

DVP16ES2_PROFILE = _build_dvp_cpu(
    model="DVP16ES2",
    section_ref="Section 2.1 ES2/EX2 Memory Map, pp. 2-2..2-4",
    d_max=9999,
    d_notes="D0..D9999 (10000 words); D1000..D1999 Special D.",
    dcmpt_min_fw="3.0",
    fw_notes="32-bit DCMPT and comparison condition setting require DVP-ES2 firmware >= 3.0.",
)


def _build_as332t_profile() -> HardwareProfile:
    models = ("AS332T-A",)
    src_prefixes = ("X", "Y", "M", "SM", "S", "T", "C", "HC", "D", "SR", "FR", "E", "K", "16#")
    dst_prefixes = ("Y", "T", "C", "HC", "D", "SR", "FR", "E")
    return HardwareProfile(
        family=HardwareFamily.AS,
        model="AS332T-A",
        profile_verified=True,
        verification_status=VerificationStatus.VERIFIED,
        is_generic_placeholder=False,
        description=(
            "Verified Delta AS300 Series CPU (AS332T-A, 32 built-in I/O, up to "
            "1024 I/Os, 128K steps) from official AS Series Programming Manual."
        ),
        firmware_notes="Based on AS Series Programming Manual AS-0249720-01 (2016/11/30).",
        data_types=(
            "BOOL",
            "BYTE",
            "WORD",
            "DWORD",
            "INT",
            "DINT",
            "UINT",
            "UDINT",
            "REAL",
            "LREAL",
            "STRING",
        ),
        device_classes=(
            DeviceClassSpec(
                prefix="X",
                name="Input Relay",
                description="Digital input bit (X0.0..X63.15) or word (X0..X63).",
                numbering_base="module.bit (0..63, .0..15)",
                addressing_format=AddressingFormat.MODULE_BIT,
                range_min=0,
                range_max=63,
                bit_min=0,
                bit_max=15,
                writable=False,
                verified=True,
                verification_status=VerificationStatus.VERIFIED,
                provenance=_as_prov("Section 2.1.1 Device Table, p. 2-2", models),
            ),
            DeviceClassSpec(
                prefix="Y",
                name="Output Relay",
                description="Digital output bit (Y0.0..Y63.15) or word (Y0..Y63).",
                numbering_base="module.bit (0..63, .0..15)",
                addressing_format=AddressingFormat.MODULE_BIT,
                range_min=0,
                range_max=63,
                bit_min=0,
                bit_max=15,
                writable=True,
                verified=True,
                verification_status=VerificationStatus.VERIFIED,
                provenance=_as_prov("Section 2.1.1 Device Table, p. 2-2", models),
            ),
            DeviceClassSpec(
                prefix="M",
                name="Auxiliary Relay",
                description="Internal auxiliary bit devices (M0..M8191).",
                numbering_base="decimal",
                addressing_format=AddressingFormat.DECIMAL,
                range_min=0,
                range_max=8191,
                writable=True,
                verified=True,
                verification_status=VerificationStatus.VERIFIED,
                provenance=_as_prov("Section 2.1.1 Device Table, p. 2-2", models),
            ),
            DeviceClassSpec(
                prefix="SM",
                name="Special Auxiliary Relay",
                description="Special system bit flags (SM0..SM2047).",
                numbering_base="decimal",
                addressing_format=AddressingFormat.DECIMAL,
                range_min=0,
                range_max=2047,
                writable=True,
                verified=True,
                verification_status=VerificationStatus.VERIFIED,
                notes="Individual SM bits have specific read/write roles in Sec 2.2.7.",
                provenance=_as_prov("Section 2.1.1 Device Table, p. 2-2", models),
            ),
            DeviceClassSpec(
                prefix="S",
                name="Stepping Relay",
                description="Stepping relays (S0..S2047).",
                numbering_base="decimal",
                addressing_format=AddressingFormat.DECIMAL,
                range_min=0,
                range_max=2047,
                writable=True,
                verified=True,
                verification_status=VerificationStatus.VERIFIED,
                provenance=_as_prov("Section 2.1.1 Device Table, p. 2-2", models),
            ),
            DeviceClassSpec(
                prefix="D",
                name="Data Register",
                description="Data registers (D0..D29999; bit access D0.0..D29999.15).",
                numbering_base="decimal / word.bit",
                addressing_format=AddressingFormat.WORD_OR_BIT,
                range_min=0,
                range_max=29999,
                bit_min=0,
                bit_max=15,
                writable=True,
                verified=True,
                verification_status=VerificationStatus.VERIFIED,
                provenance=_as_prov("Section 2.1.1 Device Table, p. 2-2", models),
            ),
            DeviceClassSpec(
                prefix="SR",
                name="Special Data Register",
                description="Special system data registers (SR0..SR2047).",
                numbering_base="decimal",
                addressing_format=AddressingFormat.DECIMAL,
                range_min=0,
                range_max=2047,
                writable=True,
                verified=True,
                verification_status=VerificationStatus.VERIFIED,
                provenance=_as_prov("Section 2.1.1 Device Table, p. 2-2", models),
            ),
            DeviceClassSpec(
                prefix="FR",
                name="File Register",
                description="File registers (FR0..FR65535).",
                numbering_base="decimal",
                addressing_format=AddressingFormat.DECIMAL,
                range_min=0,
                range_max=65535,
                writable=True,
                verified=True,
                verification_status=VerificationStatus.VERIFIED,
                provenance=_as_prov("Section 2.1.1 Device Table, p. 2-2", models),
            ),
            DeviceClassSpec(
                prefix="T",
                name="Timer",
                description="Timers (T0..T511).",
                numbering_base="decimal",
                addressing_format=AddressingFormat.DECIMAL,
                range_min=0,
                range_max=511,
                writable=True,
                verified=True,
                verification_status=VerificationStatus.VERIFIED,
                provenance=_as_prov("Section 2.1.1 Device Table, p. 2-2", models),
            ),
            DeviceClassSpec(
                prefix="C",
                name="Counter",
                description="16-bit counters (C0..C511).",
                numbering_base="decimal",
                addressing_format=AddressingFormat.DECIMAL,
                range_min=0,
                range_max=511,
                writable=True,
                verified=True,
                verification_status=VerificationStatus.VERIFIED,
                provenance=_as_prov("Section 2.1.1 Device Table, p. 2-2", models),
            ),
            DeviceClassSpec(
                prefix="HC",
                name="32-bit Counter",
                description="32-bit counters (HC0..HC255).",
                numbering_base="decimal",
                addressing_format=AddressingFormat.DECIMAL,
                range_min=0,
                range_max=255,
                writable=True,
                verified=True,
                verification_status=VerificationStatus.VERIFIED,
                provenance=_as_prov("Section 2.1.1 Device Table, p. 2-2", models),
            ),
        ),
        supported_instructions=(
            InstructionSpec(
                mnemonic="MOV",
                description="16-bit data transfer (API 0300): S -> D.",
                verified=True,
                min_operands=2,
                max_operands=2,
                operand_constraints=(
                    OperandConstraint(
                        role="S",
                        allowed_prefixes=src_prefixes,
                        allow_constants=True,
                        constant_prefixes=("K", "16#"),
                        constant_min=-32768,
                        constant_max=32767,
                    ),
                    OperandConstraint(
                        role="D",
                        allowed_prefixes=dst_prefixes,
                        allow_constants=False,
                        writable_required=True,
                    ),
                ),
                applicable_models=models,
                verification_status=VerificationStatus.VERIFIED,
                provenance=_as_prov("Chapter 6, API 0300 (MOV), pp. 6-118..6-119", models),
            ),
            InstructionSpec(
                mnemonic="DMOV",
                description="32-bit data transfer (API 0300): S -> D.",
                verified=True,
                min_operands=2,
                max_operands=2,
                operand_constraints=(
                    OperandConstraint(
                        role="S",
                        allowed_prefixes=src_prefixes,
                        allow_constants=True,
                        constant_prefixes=("K", "16#"),
                        constant_min=-2147483648,
                        constant_max=2147483647,
                    ),
                    OperandConstraint(
                        role="D",
                        allowed_prefixes=dst_prefixes,
                        allow_constants=False,
                        writable_required=True,
                    ),
                ),
                applicable_models=models,
                verification_status=VerificationStatus.VERIFIED,
                provenance=_as_prov("Chapter 6, API 0300 (DMOV), pp. 6-118..6-119", models),
            ),
            InstructionSpec(
                mnemonic="ADD",
                description="16-bit binary addition (API 0100): S1 + S2 -> D.",
                verified=True,
                min_operands=3,
                max_operands=3,
                operand_constraints=(
                    OperandConstraint(
                        role="S1",
                        allowed_prefixes=src_prefixes,
                        allow_constants=True,
                        constant_prefixes=("K", "16#"),
                        constant_min=-32768,
                        constant_max=32767,
                    ),
                    OperandConstraint(
                        role="S2",
                        allowed_prefixes=src_prefixes,
                        allow_constants=True,
                        constant_prefixes=("K", "16#"),
                        constant_min=-32768,
                        constant_max=32767,
                    ),
                    OperandConstraint(
                        role="D",
                        allowed_prefixes=dst_prefixes,
                        allow_constants=False,
                        writable_required=True,
                    ),
                ),
                applicable_models=models,
                verification_status=VerificationStatus.VERIFIED,
                provenance=_as_prov("Chapter 6.2.2, API 0100 (+), p. 6-47", models),
            ),
            InstructionSpec(
                mnemonic="RST",
                description="Reset bit/timer/counter/register (API 1000).",
                verified=True,
                min_operands=1,
                max_operands=1,
                operand_constraints=(
                    OperandConstraint(
                        role="D",
                        allowed_prefixes=("Y", "M", "SM", "S", "T", "C", "HC", "D", "SR", "FR"),
                        writable_required=True,
                    ),
                ),
                applicable_models=models,
                verification_status=VerificationStatus.VERIFIED,
                provenance=_as_prov("Chapter 6.11.2, API 1000 (RST), p. 6-253", models),
            ),
            InstructionSpec(
                mnemonic="TMR",
                description="16-bit 100ms timer (API 1001): TMR T_dev Preset.",
                verified=True,
                min_operands=2,
                max_operands=2,
                operand_constraints=(
                    OperandConstraint(role="S1", allowed_prefixes=("T",), writable_required=True),
                    OperandConstraint(
                        role="S2",
                        allowed_prefixes=("D", "SR", "FR", "K"),
                        allow_constants=True,
                        constant_prefixes=("K",),
                        constant_min=0,
                        constant_max=32767,
                    ),
                ),
                applicable_models=models,
                verification_status=VerificationStatus.VERIFIED,
                provenance=_as_prov("Chapter 6.11.2, API 1001 (TMR), p. 6-255", models),
            ),
            InstructionSpec(
                mnemonic="TMRH",
                description="16-bit 1ms timer (API 1002): TMRH T_dev Preset.",
                verified=True,
                min_operands=2,
                max_operands=2,
                operand_constraints=(
                    OperandConstraint(role="S1", allowed_prefixes=("T",), writable_required=True),
                    OperandConstraint(
                        role="S2",
                        allowed_prefixes=("D", "SR", "FR", "K"),
                        allow_constants=True,
                        constant_prefixes=("K",),
                        constant_min=0,
                        constant_max=32767,
                    ),
                ),
                applicable_models=models,
                verification_status=VerificationStatus.VERIFIED,
                provenance=_as_prov("Chapter 6.11.2, API 1002 (TMRH), p. 6-255", models),
            ),
            InstructionSpec(
                mnemonic="CNT",
                description="16-bit counter (API 1003): CNT C_dev Preset.",
                verified=True,
                min_operands=2,
                max_operands=2,
                operand_constraints=(
                    OperandConstraint(role="S1", allowed_prefixes=("C",), writable_required=True),
                    OperandConstraint(
                        role="S2",
                        allowed_prefixes=("D", "SR", "FR", "K"),
                        allow_constants=True,
                        constant_prefixes=("K",),
                        constant_min=0,
                        constant_max=32767,
                    ),
                ),
                applicable_models=models,
                verification_status=VerificationStatus.VERIFIED,
                provenance=_as_prov("Chapter 6.11.2, API 1003 (CNT), p. 6-258", models),
            ),
        ),
        timer_specs=(
            TimerSpec(
                instruction="TMR",
                device_prefix="T",
                range_min=0,
                range_max=511,
                preset_min=0,
                preset_max=32767,
                allowed_preset_prefixes=("K", "D", "SR", "FR"),
                verification_status=VerificationStatus.VERIFIED,
                provenance=_as_prov("Section 2.2.10 & API 1001, pp. 2-50..2-51, 6-255", models),
                notes="T0..T511 (T412..T511 for FB/interrupt; ST0..ST511 accumulative).",
            ),
            TimerSpec(
                instruction="TMRH",
                device_prefix="T",
                range_min=0,
                range_max=511,
                preset_min=0,
                preset_max=32767,
                allowed_preset_prefixes=("K", "D", "SR", "FR"),
                verification_status=VerificationStatus.VERIFIED,
                provenance=_as_prov("Section 2.2.10 & API 1002, pp. 2-50, 6-255", models),
            ),
        ),
        counter_specs=(
            CounterSpec(
                instruction="CNT",
                device_prefix="C",
                range_min=0,
                range_max=511,
                preset_min=0,
                preset_max=32767,
                allowed_preset_prefixes=("K", "D", "SR", "FR"),
                reset_instruction="RST",
                supports_inline_reset=False,
                verification_status=VerificationStatus.VERIFIED,
                provenance=_as_prov("Section 2.2.11 & API 1003, pp. 2-52..2-53, 6-258", models),
                notes="16-bit up counter C0..C511; reset via RST instruction.",
            ),
            CounterSpec(
                instruction="DCNT",
                device_prefix="HC",
                range_min=0,
                range_max=255,
                preset_min=-2147483648,
                preset_max=2147483647,
                allowed_preset_prefixes=("K", "D", "SR", "FR"),
                reset_instruction="DRST",
                supports_inline_reset=False,
                verification_status=VerificationStatus.VERIFIED,
                provenance=_as_prov("Section 2.1.1 & Section 2.2.12, pp. 2-2, 2-54", models),
                notes="32-bit counters HC0..HC255.",
            ),
        ),
        restrictions=(
            "Bit X/Y addresses use Module.Bit format (X0.0..X63.15, Y0.0..Y63.15); word X/Y uses X0..X63.",
            "X inputs are read-only and cannot be used as coil/write destinations.",
            "In ISPSoft, decimal constants are entered directly as integers (e.g., 50 rather than K50).",
        ),
        provenance=(
            _as_prov("Section 1.1.2 (AS332T-A Specs), p. 1-2", models),
            _as_prov("Section 2.1.1 (Device Table), p. 2-2", models),
            _as_prov("Sections 2.2.10-2.2.11 (Timers & Counters), pp. 2-50..2-53", models),
        ),
    )


AS332T_A_PROFILE = _build_as332t_profile()

AHCPU530_EN_PROFILE = HardwareProfile(
    family=HardwareFamily.AH,
    model="AHCPU530-EN",
    profile_verified=False,
    verification_status=VerificationStatus.PARTIALLY_VERIFIED,
    is_generic_placeholder=False,
    description=(
        "Partially verified Delta AH500 CPU (AHCPU530-EN: Local I/O <2304, "
        "192K program / 96K data, 3 extension racks) from AH Series Catalog. "
        "Detailed device-address ranges and instruction operand tables remain "
        "unverified until the AH500 Programming Manual is inspected."
    ),
    data_types=("BOOL", "INT", "DINT", "UINT", "UDINT", "WORD", "DWORD", "REAL", "STRING"),
    device_classes=AH_FAMILY_PROFILE.device_classes,
    supported_instructions=(),
    restrictions=(
        "Catalog-only partial verification: exact AHCPU530-EN device address limits and instruction operand constraints are unverified.",
    ),
    provenance=(
        _ah_cat_prov("CPU Selection Table, pp. 17-18", ("AHCPU530-EN",)),
    ),
)


class HardwareRegistry:
    """Registry of Delta PLC family placeholders and verified CPU model profiles."""

    def __init__(self) -> None:
        self._family_profiles: dict[HardwareFamily, HardwareProfile] = {
            HardwareFamily.UNKNOWN: UNKNOWN_PROFILE,
            HardwareFamily.DVP: DVP_FAMILY_PROFILE,
            HardwareFamily.AS: AS_FAMILY_PROFILE,
            HardwareFamily.AH: AH_FAMILY_PROFILE,
        }
        self._cpu_profiles: list[HardwareProfile] = [
            DVP14SS2_PROFILE,
            DVP16ES2_PROFILE,
            AS332T_A_PROFILE,
            AHCPU530_EN_PROFILE,
        ]
        self._cpu_index: dict[tuple[HardwareFamily, str], HardwareProfile] = {
            (p.family, self._normalize_model_key(p.model)): p
            for p in self._cpu_profiles
        }

    @staticmethod
    def _normalize_model_key(model: str) -> str:
        return model.strip().upper().replace("-", "").replace("_", "")

    def list_profiles(self) -> list[HardwareProfile]:
        """Return the 4 canonical family profiles (UNKNOWN, DVP, AS, AH)."""
        order = (
            HardwareFamily.UNKNOWN,
            HardwareFamily.DVP,
            HardwareFamily.AS,
            HardwareFamily.AH,
        )
        return [self._family_profiles[fam] for fam in order]

    def list_cpu_profiles(
        self, family: str | HardwareFamily | None = None
    ) -> list[HardwareProfile]:
        """Return registered CPU model profiles, optionally filtered by family."""
        if family is None:
            return list(self._cpu_profiles)
        fam = self._parse_family(family)
        return [p for p in self._cpu_profiles if p.family == fam]

    @staticmethod
    def _parse_family(family: str | HardwareFamily) -> HardwareFamily:
        try:
            return (
                family
                if isinstance(family, HardwareFamily)
                else HardwareFamily(str(family).strip().upper())
            )
        except ValueError as exc:
            valid = ", ".join(f.value for f in HardwareFamily)
            raise ValueError(
                f"Unsupported hardware family {family!r}. Valid families: {valid}"
            ) from exc

    def get_profile(
        self, family: str | HardwareFamily, model: str | None = None
    ) -> HardwareProfile:
        """Look up a family placeholder or exact CPU model profile."""
        fam = self._parse_family(family)
        if fam == HardwareFamily.UNKNOWN or not model:
            return self._family_profiles[fam]

        cleaned = model.strip()
        upper = cleaned.upper()
        if upper in (
            "UNKNOWN",
            self._family_profiles[fam].model.upper(),
        ):
            return self._family_profiles[fam]

        norm_key = self._normalize_model_key(cleaned)
        if (fam, norm_key) in self._cpu_index:
            return self._cpu_index[(fam, norm_key)]

        # Unrecognized model under a valid family: return explicit UNVERIFIED profile
        base = self._family_profiles[fam]
        return HardwareProfile(
            family=fam,
            model=cleaned,
            manufacturer=base.manufacturer,
            ispsoft_reference=base.ispsoft_reference,
            profile_verified=False,
            verification_status=VerificationStatus.UNVERIFIED,
            is_generic_placeholder=False,
            description=(
                f"Unverified Delta {fam.value} model '{cleaned}'. No verified "
                "official manual profile is registered for this CPU model yet."
            ),
            data_types=base.data_types,
            device_classes=base.device_classes,
            supported_instructions=(),
            restrictions=(
                f"CPU model '{cleaned}' has no verified hardware specification in DeltaForge.",
                "Do not assume device ranges or instruction support from other models.",
            ),
        )


_DEFAULT_REGISTRY = HardwareRegistry()


def get_default_registry() -> HardwareRegistry:
    """Return the shared default hardware profile registry."""
    return _DEFAULT_REGISTRY
