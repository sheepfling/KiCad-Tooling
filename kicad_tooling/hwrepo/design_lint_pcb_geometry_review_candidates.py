"""Coordinate optional REVIEW candidates produced from one PCB geometry capture."""

from __future__ import annotations

from .design_lint_pcb_coverage_common import PcbGeometrySourceEvidence
from .design_lint_pcb_track_angle_geometry_scan import track_angle_geometry_candidates_for_scan
from .design_lint_pcb_track_width_island_scan import track_width_island_candidates_for_scan
from .design_lint_policy_models import DesignLintPolicy
from .design_lint_types import Candidate
from .pcb_via_pad import (
    pcb_via_pad_overlap_candidates,
    unavailable_via_pad_overlap_candidates,
)
from .project_models import ProjectConfig
from .source_state_models import SourceHashInventory


def pcb_geometry_review_candidates_for_scan(
    config: ProjectConfig,
    policy: DesignLintPolicy,
    source_hashes: SourceHashInventory,
    *,
    evidence: PcbGeometrySourceEvidence | None = None,
    netlist_sha256: str | None = None,
    issue: str | None = None,
    via_pad_overlap_enabled: bool = False,
) -> tuple[Candidate, ...]:
    """Assemble the optional geometry findings while keeping rules in theme owners."""
    candidates = list(
        track_angle_geometry_candidates_for_scan(
            config,
            policy,
            source_hashes,
            evidence=evidence,
            netlist_sha256=netlist_sha256,
            issue=issue,
        )
    )
    candidates.extend(
        track_width_island_candidates_for_scan(
            config,
            policy,
            source_hashes,
            evidence=evidence,
            netlist_sha256=netlist_sha256,
            issue=issue,
        )
    )
    if via_pad_overlap_enabled:
        if issue is not None:
            candidates.extend(unavailable_via_pad_overlap_candidates(config, source_hashes, issue))
        elif evidence is not None and netlist_sha256 is not None:
            candidates.extend(pcb_via_pad_overlap_candidates(evidence, netlist_sha256))
        else:
            candidates.extend(
                unavailable_via_pad_overlap_candidates(
                    config,
                    source_hashes,
                    "native PCB snapshot or source-bound netlist hash is unavailable",
                )
            )
    return tuple(candidates)
