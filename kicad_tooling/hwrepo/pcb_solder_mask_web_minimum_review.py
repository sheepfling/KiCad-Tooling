"""Compare authored solder-mask web minima with source-bound KiCad board settings."""

from __future__ import annotations

from pathlib import Path

from .design_lint_policy_models import DesignLintPolicy
from .design_lint_types import Candidate
from .evidence import digest_bytes
from .pcb_drc_board_settings import (
    configured_minimum_solder_mask_sliver_nm,
    source_bound_pcb_board_settings,
)
from .pcb_solder_mask_web_minimum_models import PcbSolderMaskWebMinimumMap
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory

RULE_ID = "pcb.solder_mask_web_minimum_underconfigured"
SUPPORTED_KICAD_VERSIONS = frozenset({"10.0.0", "10.0.5"})
_DEFAULT_MINIMUM_SOLDER_MASK_SLIVER_NM = {version: 0 for version in SUPPORTED_KICAD_VERSIONS}
_SETTING_PATH = "setup/solder_mask_min_width"


def _candidate(
    board_path: str,
    source_sha256: str,
    kicad_version: str,
    requirement_map: PcbSolderMaskWebMinimumMap,
    configured_minimum_nm: int | None,
    effective_minimum_nm: int,
) -> Candidate:
    required_nm = requirement_map.minimum_solder_mask_web_width_nm
    configured_text = (
        "NOT_EXPLICIT" if configured_minimum_nm is None else str(configured_minimum_nm)
    )
    evidence = {
        "source_path": (board_path,),
        "source_sha256": (source_sha256,),
        "kicad_version": (kicad_version,),
        "setting_path": (_SETTING_PATH,),
        "requirement_map_sha256": (
            digest_bytes(requirement_map.model_dump_json().encode("utf-8")),
        ),
        "requirement_basis": (requirement_map.basis,),
        "required_minimum_solder_mask_web_width_nm": (str(required_nm),),
        "configured_minimum_solder_mask_sliver_nm": (configured_text,),
        "effective_minimum_solder_mask_sliver_nm": (str(effective_minimum_nm),),
    }
    if configured_minimum_nm is None:
        message = (
            f"KiCad {kicad_version}'s effective default solder-mask sliver minimum "
            f"({effective_minimum_nm} nm) is below the project-authored fabrication minimum "
            f"({required_nm} nm); the board does not explicitly set this floor."
        )
    else:
        message = (
            f"KiCad's configured minimum solder-mask sliver ({configured_minimum_nm} nm) is below "
            f"the project-authored fabrication minimum ({required_nm} nm); native DRC may allow "
            "solder-mask webs narrower than the reviewed limit."
        )
    return Candidate(
        rule_id=RULE_ID,
        subject=f"{board_path}#{_SETTING_PATH}",
        message=message,
        evidence=evidence,
    )


def solder_mask_web_minimum_candidates(
    root: Path,
    config: ProjectConfig,
    policy: DesignLintPolicy,
    source_hashes: SourceHashInventory,
) -> tuple[Candidate, ...]:
    """Review the solder-mask sliver floor only when the project authors one."""
    requirement_map = policy.pcb_solder_mask_web_minimum_map
    if (
        requirement_map is None
        or config.kind is not ProjectKind.PCB
        or config.kicad_version not in SUPPORTED_KICAD_VERSIONS
    ):
        return ()
    source = source_bound_pcb_board_settings(root, config, source_hashes)
    if source is None:
        raise ValueError("Project-authored solder-mask web minimum requires a hashed PCB source")
    try:
        configured_minimum_nm = configured_minimum_solder_mask_sliver_nm(source.document)
    except (ValueError, TypeError) as exc:
        raise ValueError(
            f"{source.board_path}: could not read KiCad minimum solder-mask sliver: {exc}"
        ) from exc
    effective_minimum_nm = (
        _DEFAULT_MINIMUM_SOLDER_MASK_SLIVER_NM[config.kicad_version]
        if configured_minimum_nm is None
        else configured_minimum_nm
    )
    if effective_minimum_nm >= requirement_map.minimum_solder_mask_web_width_nm:
        return ()
    return (
        _candidate(
            source.board_path,
            source.source_sha256,
            source.kicad_version,
            requirement_map,
            configured_minimum_nm,
            effective_minimum_nm,
        ),
    )
