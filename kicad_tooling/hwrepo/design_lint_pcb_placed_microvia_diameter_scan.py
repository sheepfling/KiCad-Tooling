"""Integrate placed microvia review into the shared native geometry scan."""

from .design_lint_pcb_coverage_common import PcbGeometrySourceEvidence
from .design_lint_pcb_placed_microvia_diameter import (
    placed_microvia_diameter_candidates,
    unavailable_placed_microvia_diameter_candidate,
)
from .design_lint_policy_models import DesignLintPolicy
from .design_lint_types import Candidate
from .project_models import ProjectKind


def placed_microvia_scan_enabled(kind: ProjectKind, policy: DesignLintPolicy) -> bool:
    """Require an authored map and respect the project rule override."""
    override = next(
        (
            item
            for item in policy.effective_rules
            if item.rule_id == "pcb.placed_microvia_diameter_below_minimum"
        ),
        None,
    )
    return (
        kind is ProjectKind.PCB
        and policy.pcb_placed_microvia_diameter_map is not None
        and (override is None or override.mode != "off")
    )


def scan_placed_microvias(
    evidence: PcbGeometrySourceEvidence, policy: DesignLintPolicy
) -> tuple[Candidate, ...]:
    """Run the configured check on the shared source-bound snapshot."""
    requirement = policy.pcb_placed_microvia_diameter_map
    if requirement is None:
        return ()
    return placed_microvia_diameter_candidates(evidence, requirement)


def unavailable_placed_microvias(
    board: str, issue: str, board_hash: str | None
) -> tuple[Candidate, ...]:
    """Represent unavailable geometry without treating it as a clean scan."""
    return (unavailable_placed_microvia_diameter_candidate(board, issue, board_hash),)
