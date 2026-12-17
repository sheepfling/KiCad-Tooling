"""Coordinate source-bound reviews of saved zone hatch settings."""

from pathlib import Path

from .design_lint_policy_models import DesignLintPolicy
from .design_lint_types import Candidate
from .pcb_zone_hatch_border_review import zone_hatch_border_candidates
from .pcb_zone_hatch_gap_review import zone_hatch_gap_candidates
from .pcb_zone_hatch_hole_area_review import zone_hatch_hole_area_candidates
from .pcb_zone_hatch_orientation_review import zone_hatch_orientation_candidates
from .pcb_zone_hatch_smoothing_review import zone_hatch_smoothing_candidates
from .pcb_zone_hatch_smoothing_value_review import zone_hatch_smoothing_value_candidates
from .pcb_zone_hatch_thickness_review import zone_hatch_thickness_candidates
from .project_models import ProjectConfig
from .source_state_models import SourceHashInventory


def hatch_zone_candidates(
    root: Path, config: ProjectConfig, policy: DesignLintPolicy, hashes: SourceHashInventory
) -> tuple[Candidate, ...]:
    """Collect independent hatch checks for the same source inventory."""
    return (
        *zone_hatch_smoothing_value_candidates(root, config, policy, hashes),
        *zone_hatch_smoothing_candidates(root, config, policy, hashes),
        *zone_hatch_border_candidates(root, config, policy, hashes),
        *zone_hatch_hole_area_candidates(root, config, policy, hashes),
        *zone_hatch_orientation_candidates(root, config, policy, hashes),
        *zone_hatch_thickness_candidates(root, config, policy, hashes),
        *zone_hatch_gap_candidates(root, config, policy, hashes),
    )
