"""Compare a project-authored solder-mask web minimum with native PCB setup."""

from __future__ import annotations

from decimal import Decimal, DecimalException, InvalidOperation
from pathlib import Path

from .design_lint_pcb_coverage_common import map_sha256
from .design_lint_policy_models import DesignLintPolicy
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate
from .kicad_sexpr import sexpr_atoms, sexpr_nodes, sexpr_root
from .pcb_board_source_binding import (
    read_source_bound_pcb_board,
    verify_source_bound_pcb_board_unchanged,
)
from .pcb_solder_mask_web_models import PcbSolderMaskWebMap
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory

RULE_ID: DesignLintRuleId = "pcb.solder_mask_web_requirement_coverage"
UNCONFIGURED_RULE_ID: DesignLintRuleId = "pcb.solder_mask_web_requirement_unconfigured"
SUPPORTED_SOLDER_MASK_WEB_KICAD_VERSIONS = frozenset({"10.0.0", "10.0.5"})


def _rule_enabled(policy: DesignLintPolicy, rule_id: DesignLintRuleId) -> bool:
    return any(item.rule_id == rule_id and item.mode != "off" for item in policy.rules)


def _rule_disabled(policy: DesignLintPolicy, rule_id: DesignLintRuleId) -> bool:
    return any(item.rule_id == rule_id and item.mode == "off" for item in policy.rules)


def _board_path(config: ProjectConfig) -> str:
    return Path(str(config.project)).with_suffix(".kicad_pcb").as_posix()


def _configured_minimum_web_nm(source: str) -> int:
    """Read the one saved board minimum, using KiCad's documented zero default."""
    board = sexpr_root(source, "kicad_pcb")
    setups = sexpr_nodes(source, board, "setup")
    if len(setups) > 1:
        raise ValueError("board has multiple setup records")
    if not setups:
        return 0
    values = sexpr_nodes(source, setups[0], "solder_mask_min_width")
    if len(values) > 1:
        raise ValueError("board setup has multiple solder_mask_min_width values")
    if not values:
        return 0
    atoms = sexpr_atoms(source, values[0])
    if len(atoms) != 2:
        raise ValueError("solder_mask_min_width must contain one numeric value")
    if len(atoms[1]) > 128:
        raise ValueError("solder_mask_min_width numeric value is too long")
    try:
        millimeters = Decimal(atoms[1])
    except InvalidOperation as exc:
        raise ValueError("solder_mask_min_width is not a decimal value") from exc
    if not millimeters.is_finite() or millimeters < 0:
        raise ValueError("solder_mask_min_width must be finite and nonnegative")
    try:
        nanometers = millimeters * 1_000_000
    except DecimalException as exc:
        raise ValueError("solder_mask_min_width is outside the supported numeric range") from exc
    if not nanometers.is_finite() or nanometers.adjusted() > 18:
        raise ValueError("solder_mask_min_width is outside the supported numeric range")
    if nanometers != nanometers.to_integral_value():
        raise ValueError("solder_mask_min_width is more precise than one nanometer")
    return int(nanometers)


def _candidate(
    config: ProjectConfig,
    source_hashes: SourceHashInventory,
    requirements: PcbSolderMaskWebMap | None,
    issue: str,
    *,
    rule_id: DesignLintRuleId = RULE_ID,
    configured_web_nm: int | None = None,
    board_sha256: str | None = None,
) -> Candidate:
    board_path = _board_path(config)
    minimum_web_nm = (
        str(requirements.minimum_web_um * 1_000) if requirements is not None else "<missing>"
    )
    requirement_hash = map_sha256(requirements) if requirements is not None else "<missing>"
    configured = str(configured_web_nm) if configured_web_nm is not None else "<unavailable>"
    return Candidate(
        rule_id=rule_id,
        subject=f"{board_path} solder-mask minimum web width",
        message=issue,
        evidence={
            "board_path": (board_path,),
            "board_sha256": (board_sha256 or source_hashes.get(board_path, "<unavailable>"),),
            "kicad_version": (config.kicad_version,),
            "pcb_solder_mask_web_map_sha256": (requirement_hash,),
            "required_minimum_web_nm": (minimum_web_nm,),
            "configured_minimum_web_nm": (configured,),
        },
    )


def solder_mask_web_requirement_candidates(
    root: Path,
    config: ProjectConfig,
    policy: DesignLintPolicy,
    source_hashes: SourceHashInventory,
) -> tuple[Candidate, ...]:
    """Review missing or weaker native mask-web settings against project intent."""
    if config.kind is not ProjectKind.PCB or not _rule_enabled(policy, RULE_ID):
        return ()

    requirements = policy.pcb_solder_mask_web_map
    if requirements is None:
        return (
            _candidate(
                config,
                source_hashes,
                None,
                "Solder-mask web coverage is incomplete because no "
                "pcb_solder_mask_web_map is configured.",
            ),
        )
    if config.kicad_version not in SUPPORTED_SOLDER_MASK_WEB_KICAD_VERSIONS:
        return (
            _candidate(
                config,
                source_hashes,
                requirements,
                f"Solder-mask web coverage is incomplete for unvalidated KiCad "
                f"version {config.kicad_version!r}.",
            ),
        )

    board = read_source_bound_pcb_board(root, config, source_hashes)
    if board is None:
        return (
            _candidate(
                config,
                source_hashes,
                requirements,
                "Solder-mask web coverage is incomplete because the current PCB source "
                "is not present in the source-hash inventory.",
            ),
        )

    try:
        configured_web_nm = _configured_minimum_web_nm(board.source.decode("utf-8"))
    except (UnicodeError, ValueError) as exc:
        verify_source_bound_pcb_board_unchanged(board)
        return (
            _candidate(
                config,
                source_hashes,
                requirements,
                f"Solder-mask web coverage is incomplete: {exc}.",
                board_sha256=board.sha256,
            ),
        )
    verify_source_bound_pcb_board_unchanged(board)

    required_web_nm = requirements.minimum_web_um * 1_000
    if configured_web_nm >= required_web_nm:
        return ()
    configured_mm = Decimal(configured_web_nm) / 1_000_000
    required_mm = Decimal(required_web_nm) / 1_000_000
    return (
        _candidate(
            config,
            source_hashes,
            requirements,
            f"KiCad's configured solder-mask minimum web width is {configured_mm:.3f} mm, "
            f"below the project-authored minimum of {required_mm:.3f} mm. Set the board "
            "minimum from the approved project or fabricator requirement, then run native DRC.",
            configured_web_nm=configured_web_nm,
            board_sha256=board.sha256,
        ),
    )


def solder_mask_web_requirement_unconfigured_candidates(
    root: Path,
    config: ProjectConfig,
    policy: DesignLintPolicy,
    source_hashes: SourceHashInventory,
) -> tuple[Candidate, ...]:
    """Prompt when an authoritative PCB has no authored minimum-web decision."""
    if config.kind is not ProjectKind.PCB or _rule_disabled(policy, UNCONFIGURED_RULE_ID):
        return ()
    if policy.pcb_solder_mask_web_map is not None:
        return ()

    board = read_source_bound_pcb_board(root, config, source_hashes)
    if board is None:
        issue = (
            "Solder-mask minimum-web coverage is unconfigured, and the current PCB source "
            "is not present in the source-hash inventory."
        )
        board_sha256 = None
    elif config.kicad_version not in SUPPORTED_SOLDER_MASK_WEB_KICAD_VERSIONS:
        verify_source_bound_pcb_board_unchanged(board)
        issue = (
            "Solder-mask minimum-web coverage is unconfigured, and the source has not been "
            f"validated for KiCad {config.kicad_version!r}."
        )
        board_sha256 = board.sha256
    else:
        verify_source_bound_pcb_board_unchanged(board)
        issue = (
            "No project-authored solder-mask minimum-web decision is configured. Add "
            "pcb_solder_mask_web_map from the reviewed fabrication basis; use "
            "minimum_web_um: 0 to record that no specific minimum is specified, or disable "
            "this prompt with a project reason when the check does not apply."
        )
        board_sha256 = board.sha256

    return (
        _candidate(
            config,
            source_hashes,
            None,
            issue,
            rule_id=UNCONFIGURED_RULE_ID,
            board_sha256=board_sha256,
        ),
    )
