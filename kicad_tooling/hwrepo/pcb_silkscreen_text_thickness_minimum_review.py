"""Compare authored silkscreen text-thickness minima with source-bound KiCad settings."""

from __future__ import annotations

from pathlib import Path

from .design_lint_policy_models import DesignLintPolicy
from .design_lint_types import Candidate
from .evidence import digest_bytes
from .pcb_drc_project_settings import (
    configured_minimum_text_thickness_nm,
    source_bound_pcb_drc_project_settings,
)
from .pcb_silkscreen_text_thickness_minimum_models import PcbSilkscreenTextThicknessMinimumMap
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory

RULE_ID = "pcb.silkscreen_text_thickness_minimum_underconfigured"
SUPPORTED_KICAD_VERSIONS = frozenset({"10.0.0", "10.0.5"})
_SETTING_PATH = "board/design_settings/rules/min_text_thickness"


def _candidate(
    project_path: str,
    source_sha256: str,
    kicad_version: str,
    requirement_map: PcbSilkscreenTextThicknessMinimumMap,
    configured_minimum_nm: int | None,
) -> Candidate:
    required_nm = requirement_map.minimum_silkscreen_text_thickness_nm
    configured_text = (
        "NOT_EXPLICIT" if configured_minimum_nm is None else str(configured_minimum_nm)
    )
    if configured_minimum_nm is None:
        message = (
            "KiCad's minimum silkscreen text thickness is not explicitly configured, so the "
            f"project-authored minimum ({required_nm} nm) cannot be verified."
        )
    else:
        message = (
            f"KiCad's configured minimum silkscreen text thickness ({configured_minimum_nm} nm) "
            f"is below the project-authored minimum ({required_nm} nm)."
        )
    return Candidate(
        rule_id=RULE_ID,
        subject=f"{project_path}#{_SETTING_PATH}",
        message=message,
        evidence={
            "source_path": (project_path,),
            "source_sha256": (source_sha256,),
            "kicad_version": (kicad_version,),
            "setting_path": (_SETTING_PATH,),
            "requirement_map_sha256": (
                digest_bytes(requirement_map.model_dump_json().encode("utf-8")),
            ),
            "requirement_basis": (requirement_map.basis,),
            "required_minimum_silkscreen_text_thickness_nm": (str(required_nm),),
            "configured_minimum_silkscreen_text_thickness_nm": (configured_text,),
        },
    )


def silkscreen_text_thickness_minimum_candidates(
    root: Path,
    config: ProjectConfig,
    policy: DesignLintPolicy,
    source_hashes: SourceHashInventory,
) -> tuple[Candidate, ...]:
    """Review explicit authored minimums against the current KiCad project source."""
    requirement_map = policy.pcb_silkscreen_text_thickness_minimum_map
    if (
        requirement_map is None
        or config.kind is not ProjectKind.PCB
        or config.kicad_version not in SUPPORTED_KICAD_VERSIONS
    ):
        return ()
    source = source_bound_pcb_drc_project_settings(root, config, source_hashes)
    if source is None:
        raise ValueError(
            "Project-authored silkscreen text-thickness minimum requires hashed KiCad settings"
        )
    try:
        configured_minimum_nm = configured_minimum_text_thickness_nm(source.document)
    except (ValueError, TypeError) as exc:
        raise ValueError(
            f"{source.project_path}: could not read KiCad minimum silkscreen text thickness: {exc}"
        ) from exc
    if (
        configured_minimum_nm is not None
        and configured_minimum_nm >= requirement_map.minimum_silkscreen_text_thickness_nm
    ):
        return ()
    return (
        _candidate(
            source.project_path,
            source.source_sha256,
            source.kicad_version,
            requirement_map,
            configured_minimum_nm,
        ),
    )
