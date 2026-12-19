"""Integrate placed microvia review into the shared native geometry scan."""

from .design_lint_pcb_coverage_common import PcbGeometrySourceEvidence
from .design_lint_pcb_pad_via_span import (
    pad_via_span_candidates,
    unavailable_pad_via_span_candidate,
)
from .design_lint_pcb_placed_microvia_annular import (
    placed_microvia_annular_candidates,
    unavailable_placed_microvia_annular_candidate,
)
from .design_lint_pcb_placed_microvia_diameter import (
    placed_microvia_diameter_candidates,
    unavailable_placed_microvia_diameter_candidate,
)
from .design_lint_pcb_placed_microvia_drill import (
    placed_microvia_drill_candidates,
    unavailable_placed_microvia_drill_candidate,
)
from .design_lint_pcb_placed_via_annular import (
    placed_via_annular_candidates,
    unavailable_placed_via_annular_candidate,
)
from .design_lint_pcb_placed_via_aspect import (
    placed_via_aspect_candidates,
    unavailable_placed_via_aspect_candidate,
)
from .design_lint_pcb_placed_via_diameter import (
    placed_via_diameter_candidates,
    unavailable_placed_via_diameter_candidate,
)
from .design_lint_pcb_placed_via_drill import (
    placed_via_drill_candidates,
    unavailable_placed_via_drill_candidate,
)
from .design_lint_pcb_required_via_span import (
    required_via_span_candidates,
    unavailable_required_via_span_candidate,
)
from .design_lint_policy_models import DesignLintPolicy
from .design_lint_types import Candidate
from .project_models import ProjectKind


def placed_microvia_scan_enabled(kind: ProjectKind, policy: DesignLintPolicy) -> bool:
    """Require an authored map and respect the project rule override."""
    modes = {item.rule_id: item.mode for item in policy.effective_rules}
    return kind is ProjectKind.PCB and any(
        requirement is not None and modes.get(rule_id) != "off"
        for rule_id, requirement in (
            ("pcb.placed_microvia_diameter_below_minimum", policy.pcb_placed_microvia_diameter_map),
            ("pcb.placed_microvia_drill_below_minimum", policy.pcb_placed_microvia_drill_map),
            ("pcb.placed_microvia_annular_below_minimum", policy.pcb_placed_microvia_annular_map),
            ("pcb.placed_via_annular_below_minimum", policy.pcb_placed_via_annular_map),
            ("pcb.placed_via_drill_below_minimum", policy.pcb_placed_via_drill_map),
            ("pcb.placed_via_diameter_below_minimum", policy.pcb_placed_via_diameter_map),
            ("pcb.placed_via_aspect_ratio_exceeded", policy.pcb_placed_via_aspect_map),
            ("pcb.required_via_span_missing", policy.pcb_required_via_span_map),
            ("pcb.pad_via_span_incomplete", policy.pcb_pad_via_span_map),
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
    annular = policy.pcb_placed_microvia_annular_map
    if annular is not None and modes.get("pcb.placed_microvia_annular_below_minimum") != "off":
        candidates += placed_microvia_annular_candidates(evidence, annular)
    via_annular = policy.pcb_placed_via_annular_map
    if via_annular is not None and modes.get("pcb.placed_via_annular_below_minimum") != "off":
        candidates += placed_via_annular_candidates(evidence, via_annular)
    via_drill = policy.pcb_placed_via_drill_map
    if via_drill is not None and modes.get("pcb.placed_via_drill_below_minimum") != "off":
        candidates += placed_via_drill_candidates(evidence, via_drill)
    diameter = policy.pcb_placed_via_diameter_map
    if diameter is not None and modes.get("pcb.placed_via_diameter_below_minimum") != "off":
        candidates += placed_via_diameter_candidates(evidence, diameter)
    aspect = policy.pcb_placed_via_aspect_map
    if aspect is not None and modes.get("pcb.placed_via_aspect_ratio_exceeded") != "off":
        candidates += placed_via_aspect_candidates(evidence, aspect)
    required = policy.pcb_required_via_span_map
    if required is not None and modes.get("pcb.required_via_span_missing") != "off":
        candidates += required_via_span_candidates(evidence, required)
    pad = policy.pcb_pad_via_span_map
    if pad is not None and modes.get("pcb.pad_via_span_incomplete") != "off":
        candidates += pad_via_span_candidates(evidence, pad)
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
    if (
        policy.pcb_placed_microvia_annular_map is not None
        and modes.get("pcb.placed_microvia_annular_below_minimum") != "off"
    ):
        candidates += (unavailable_placed_microvia_annular_candidate(board, issue, board_hash),)
    if (
        policy.pcb_placed_via_annular_map is not None
        and modes.get("pcb.placed_via_annular_below_minimum") != "off"
    ):
        candidates += (unavailable_placed_via_annular_candidate(board, issue, board_hash),)
    if (
        policy.pcb_placed_via_drill_map is not None
        and modes.get("pcb.placed_via_drill_below_minimum") != "off"
    ):
        candidates += (unavailable_placed_via_drill_candidate(board, issue, board_hash),)
    if (
        policy.pcb_placed_via_diameter_map is not None
        and modes.get("pcb.placed_via_diameter_below_minimum") != "off"
    ):
        candidates += (unavailable_placed_via_diameter_candidate(board, issue, board_hash),)
    if (
        policy.pcb_placed_via_aspect_map is not None
        and modes.get("pcb.placed_via_aspect_ratio_exceeded") != "off"
    ):
        candidates += (unavailable_placed_via_aspect_candidate(board, issue, board_hash),)
    if (
        policy.pcb_required_via_span_map is not None
        and modes.get("pcb.required_via_span_missing") != "off"
    ):
        candidates += (unavailable_required_via_span_candidate(board, issue, board_hash),)
    if (
        policy.pcb_pad_via_span_map is not None
        and modes.get("pcb.pad_via_span_incomplete") != "off"
    ):
        candidates += (unavailable_pad_via_span_candidate(board, issue, board_hash),)
    return candidates
