"""Integrate placed microvia review into the shared native geometry scan."""

from .design_lint_pcb_coverage_common import PcbGeometrySourceEvidence
from .design_lint_pcb_placed_microvia_diameter import (
    placed_microvia_diameter_candidates,
    unavailable_placed_microvia_diameter_candidate,
)
from .design_lint_pcb_placed_microvia_drill import (
    placed_microvia_drill_candidates,
    unavailable_placed_microvia_drill_candidate,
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
    drill_override = next(
        (
            item
            for item in policy.effective_rules
            if item.rule_id == "pcb.placed_microvia_drill_below_minimum"
        ),
        None,
    )
    return kind is ProjectKind.PCB and (
        (
            policy.pcb_placed_microvia_diameter_map is not None
            and (override is None or override.mode != "off")
        )
        or (
            policy.pcb_placed_microvia_drill_map is not None
            and (drill_override is None or drill_override.mode != "off")
        )
    )


def scan_placed_microvias(
    evidence: PcbGeometrySourceEvidence, policy: DesignLintPolicy
) -> tuple[Candidate, ...]:
    """Run the configured check on the shared source-bound snapshot."""
    modes = {item.rule_id: item.mode for item in policy.effective_rules}
    diameter = policy.pcb_placed_microvia_diameter_map
    drill = policy.pcb_placed_microvia_drill_map
    candidates: tuple[Candidate, ...] = ()
    if diameter is not None and modes.get("pcb.placed_microvia_diameter_below_minimum") != "off":
        candidates += placed_microvia_diameter_candidates(evidence, diameter)
    if drill is not None and modes.get("pcb.placed_microvia_drill_below_minimum") != "off":
        candidates += placed_microvia_drill_candidates(evidence, drill)
    return candidates


def unavailable_placed_microvias(
    board: str, issue: str, board_hash: str | None, policy: DesignLintPolicy
) -> tuple[Candidate, ...]:
    """Represent unavailable geometry without treating it as a clean scan."""
    modes = {item.rule_id: item.mode for item in policy.effective_rules}
    candidates: tuple[Candidate, ...] = ()
    if (
        policy.pcb_placed_microvia_diameter_map is not None
        and modes.get("pcb.placed_microvia_diameter_below_minimum") != "off"
    ):
        candidates += (unavailable_placed_microvia_diameter_candidate(board, issue, board_hash),)
    if (
        policy.pcb_placed_microvia_drill_map is not None
        and modes.get("pcb.placed_microvia_drill_below_minimum") != "off"
    ):
        candidates += (unavailable_placed_microvia_drill_candidate(board, issue, board_hash),)
    return candidates
