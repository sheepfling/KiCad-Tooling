"""Bind via-under-body candidates to retained native PCB geometry evidence."""

from __future__ import annotations

from .design_lint_pcb_coverage_common import PcbGeometrySourceEvidence
from .design_lint_policy_models import DesignLintPolicy
from .design_lint_types import Candidate
from .discovery import ProjectConfig
from .pcb_via_under_body import pcb_via_under_body_candidates
from .pcb_via_under_body_models import PcbViaUnderBodyConfig
from .project_models import ProjectKind


def pcb_via_under_body_scan_disabled(config: ProjectConfig, policy: DesignLintPolicy) -> bool:
    """Keep this convex-hull heuristic opt-in for PCB projects."""
    if config.kind is not ProjectKind.PCB:
        return True
    override = next(
        (item for item in policy.effective_rules if item.rule_id == "pcb.via_under_body"), None
    )
    return override is None or override.mode == "off"


def pcb_via_under_body_candidates_from_evidence(
    evidence: PcbGeometrySourceEvidence,
    config: PcbViaUnderBodyConfig | None,
) -> tuple[Candidate, ...]:
    """Evaluate the scoped heuristic against the exact captured board snapshot."""
    return pcb_via_under_body_candidates(
        evidence.snapshot,
        board_sha256=evidence.board_sha256,
        snapshot_sha256=evidence.snapshot_sha256,
        config=config,
    )
