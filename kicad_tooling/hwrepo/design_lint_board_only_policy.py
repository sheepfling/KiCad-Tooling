"""Admit only policy maps evaluated by the board-only rule lane."""

from .design_lint_policy_models import DesignLintPolicy

# These maps are consumed by collect_pcb_rule_candidates. Other maps need
# schematic connectivity or a separate geometry/coverage scan.
BOARD_RULE_MAPS = frozenset(
    [
        "pcb_board_thickness_map",
        "pcb_clearance_minimum_map",
        "pcb_connection_width_minimum_map",
        "pcb_copper_edge_clearance_minimum_map",
        "pcb_copper_hole_clearance_minimum_map",
        "pcb_copper_stack_map",
        "pcb_creepage_rule_map",
        "pcb_drill_minimum_map",
        "pcb_hole_to_hole_clearance_minimum_map",
        "pcb_mask_expansion_map",
        "pcb_microvia_drill_minimum_map",
        "pcb_microvia_diameter_minimum_map",
        "pcb_paste_aperture_map",
        "pcb_paste_margin_map",
        "pcb_paste_ratio_map",
        "pcb_physical_clearance_rule_map",
        "pcb_physical_hole_clearance_rule_map",
        "pcb_silkscreen_clearance_minimum_map",
        "pcb_silkscreen_text_height_minimum_map",
        "pcb_silkscreen_text_thickness_minimum_map",
        "pcb_solder_mask_web_minimum_map",
        "pcb_thermal_spoke_minimum_map",
        "pcb_track_width_minimum_map",
        "pcb_via_annular_width_map",
        "pcb_via_diameter_minimum_map",
        "pcb_mechanical_edge_clearance_map",
        "pcb_zone_clearance_map",
        "pcb_zone_fill_mode_map",
        "pcb_zone_hatch_border_map",
        "pcb_zone_hatch_gap_map",
        "pcb_zone_hatch_hole_area_map",
        "pcb_zone_hatch_orientation_map",
        "pcb_zone_hatch_smoothing_map",
        "pcb_zone_hatch_smoothing_value_map",
        "pcb_zone_hatch_thickness_map",
        "pcb_zone_island_area_map",
        "pcb_zone_island_removal_map",
        "pcb_zone_pad_connection_map",
        "pcb_zone_priority_map",
        "pcb_zone_thermal_gap_map",
        "pcb_zone_thermal_width_map",
        "pcb_zone_thickness_map",
    ]
)


def unsupported_board_only_policy(policy: DesignLintPolicy) -> tuple[str, ...]:
    """Identify configured maps that this lane cannot evaluate."""
    decisions = {"schema_version", "review_date", "rules", "ignores"}
    return tuple(
        sorted(
            name
            for name in type(policy).model_fields
            if name not in decisions | BOARD_RULE_MAPS and getattr(policy, name) not in (None, ())
        )
    )
