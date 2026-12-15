"""Compare authored copper-to-edge clearance minima with KiCad DRC settings."""

from __future__ import annotations

from pathlib import Path

from .design_lint_policy_models import DesignLintPolicy
from .design_lint_types import Candidate
from .evidence import digest_bytes
from .pcb_copper_edge_clearance_minimum_models import PcbCopperEdgeClearanceMinimumMap
from .pcb_drc_project_settings import (
    configured_minimum_copper_edge_clearance_nm,
    source_bound_pcb_drc_project_settings,
)
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory

RULE_ID = "pcb.copper_edge_clearance_minimum_underconfigured"
_DEFAULT_MINIMUM_COPPER_EDGE_CLEARANCE_NM = {
    "10.0.0": 500_000,
    "10.0.5": 500_000,
}
SUPPORTED_KICAD_VERSIONS = frozenset(_DEFAULT_MINIMUM_COPPER_EDGE_CLEARANCE_NM)
_SETTING_PATH = "board/design_settings/rules/min_copper_edge_clearance"


def _candidate(
    project_path: str,
    source_sha256: str,
    kicad_version: str,
    requirement_map: PcbCopperEdgeClearanceMinimumMap,
    configured_minimum_nm: int | None,
    effective_minimum_nm: int,
) -> Candidate:
    required_nm = requirement_map.minimum_copper_edge_clearance_nm
    configured_text = (
        "NOT_EXPLICIT" if configured_minimum_nm is None else str(configured_minimum_nm)
    )
    evidence = {
        "source_path": (project_path,),
        "source_sha256": (source_sha256,),
        "kicad_version": (kicad_version,),
        "setting_path": (_SETTING_PATH,),
        "requirement_map_sha256": (
            digest_bytes(requirement_map.model_dump_json().encode("utf-8")),
        ),
        "requirement_basis": (requirement_map.basis,),
        "required_minimum_copper_edge_clearance_nm": (str(required_nm),),
        "configured_minimum_copper_edge_clearance_nm": (configured_text,),
        "effective_minimum_copper_edge_clearance_nm": (str(effective_minimum_nm),),
    }
    if configured_minimum_nm is None:
        message = (
            f"KiCad {kicad_version}'s effective default copper-to-edge clearance "
            f"({effective_minimum_nm} nm) is below the project-authored fabrication minimum "
            f"({required_nm} nm); the project does not explicitly set this board-wide floor."
        )
    else:
        message = (
            f"KiCad's configured minimum copper-to-edge clearance ({configured_minimum_nm} nm) "
            f"is below the project-authored fabrication minimum ({required_nm} nm); native DRC "
            "may allow copper closer to the board edge than the reviewed limit."
        )
    return Candidate(
        rule_id=RULE_ID,
        subject=f"{project_path}#{_SETTING_PATH}",
        message=message,
        evidence=evidence,
    )


def copper_edge_clearance_minimum_candidates(
    root: Path,
    config: ProjectConfig,
    policy: DesignLintPolicy,
    source_hashes: SourceHashInventory,
) -> tuple[Candidate, ...]:
    """Review the board-edge clearance floor only when a project authors it."""
    requirement_map = policy.pcb_copper_edge_clearance_minimum_map
    if (
        requirement_map is None
        or config.kind is not ProjectKind.PCB
        or config.kicad_version not in SUPPORTED_KICAD_VERSIONS
    ):
        return ()
    source = source_bound_pcb_drc_project_settings(root, config, source_hashes)
    if source is None:
        raise ValueError("Project-authored copper-to-edge minimum requires KiCad settings")
    try:
        configured_minimum_nm = configured_minimum_copper_edge_clearance_nm(source.document)
    except (ValueError, TypeError) as exc:
        raise ValueError(
            f"{source.project_path}: could not read KiCad minimum copper-to-edge clearance: {exc}"
        ) from exc
    effective_minimum_nm = (
        _DEFAULT_MINIMUM_COPPER_EDGE_CLEARANCE_NM[config.kicad_version]
        if configured_minimum_nm is None
        else configured_minimum_nm
    )
    if effective_minimum_nm >= requirement_map.minimum_copper_edge_clearance_nm:
        return ()
    return (
        _candidate(
            source.project_path,
            source.source_sha256,
            source.kicad_version,
            requirement_map,
            configured_minimum_nm,
            effective_minimum_nm,
        ),
    )
