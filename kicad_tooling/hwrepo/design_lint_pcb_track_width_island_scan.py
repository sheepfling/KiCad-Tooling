"""Enable and source-bind opt-in PCB track-width island review."""

from __future__ import annotations

from typing import Literal

from .design_lint_pcb_coverage_common import PcbGeometrySourceEvidence
from .design_lint_policy_models import DesignLintPolicy
from .design_lint_types import Candidate
from .pcb_track_width_islands import (
    short_track_width_island_candidates,
    unavailable_short_track_width_island_candidate,
)
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory

TrackWidthIslandMode = Literal["review", "block", "off"]


def track_width_island_mode(policy: DesignLintPolicy) -> TrackWidthIslandMode:
    """Return the project's opt-in disposition for the width-island heuristic."""
    override = next(
        (item for item in policy.rules if item.rule_id == "pcb.track_width_island_review"),
        None,
    )
    return "off" if override is None else override.mode


def track_width_island_scan_required(config: ProjectConfig, policy: DesignLintPolicy) -> bool:
    """Return whether this PCB project requests source-bound width-island evidence."""
    return (
        config.kind is ProjectKind.PCB
        and track_width_island_mode(policy) != "off"
        and policy.pcb_track_width_consistency_map is not None
    )


def track_width_island_candidates_for_scan(
    config: ProjectConfig,
    policy: DesignLintPolicy,
    source_hashes: SourceHashInventory,
    *,
    evidence: PcbGeometrySourceEvidence | None = None,
    netlist_sha256: str | None = None,
    issue: str | None = None,
) -> tuple[Candidate, ...]:
    """Return enabled heuristic candidates or one explicit incomplete-evidence item."""
    if track_width_island_mode(policy) == "off":
        return ()
    options = policy.pcb_track_width_consistency_map
    if options is None:
        issue = issue or "no pcb_track_width_consistency_map supplies the project threshold"
    if issue is not None:
        return (
            unavailable_short_track_width_island_candidate(config, source_hashes, issue, options),
        )
    if evidence is None or netlist_sha256 is None or options is None:
        return (
            unavailable_short_track_width_island_candidate(
                config,
                source_hashes,
                "native PCB snapshot or source-bound netlist hash is unavailable",
                options,
            ),
        )
    return short_track_width_island_candidates(options, evidence, netlist_sha256)
