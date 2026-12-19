"""Coordinate source-bound PCB rule and native-setting candidate collection."""

from pathlib import Path

from .design_lint_policy_models import DesignLintPolicy
from .design_lint_types import Candidate
from .pcb_board_thickness_review import board_thickness_candidates
from .pcb_clearance_minimum_review import clearance_minimum_candidates
from .pcb_connection_width_minimum_review import connection_width_minimum_candidates
from .pcb_copper_edge_clearance_minimum_review import copper_edge_clearance_minimum_candidates
from .pcb_copper_hole_clearance_minimum_review import copper_hole_clearance_minimum_candidates
from .pcb_copper_stack_review import copper_stack_candidates
from .pcb_creepage_rule_review import creepage_rule_candidates
from .pcb_diff_pair_preset_gap_floor_review import diff_pair_preset_gap_floor_candidates
from .pcb_diff_pair_preset_width_floor_review import diff_pair_preset_width_floor_candidates
from .pcb_drc_exclusion_review import source_bound_pcb_drc_exclusion_candidates
from .pcb_drc_global_severity_review import (
    downgraded_electrical_drc_check_candidates,
    downgraded_miscellaneous_drc_check_candidates,
    downgraded_signal_integrity_drc_check_candidates,
    ignored_core_native_drc_check_candidates,
    ignored_dfm_native_drc_check_candidates,
    ignored_warning_default_native_drc_check_candidates,
    warning_core_native_drc_check_candidates,
    warning_dfm_native_drc_check_candidates,
)
from .pcb_drill_minimum_review import plated_hole_drill_minimum_candidates
from .pcb_dru_rule_review import (
    custom_drc_casefold_rule_name_collision_candidates,
    custom_drc_conflicting_severity_candidates,
    custom_drc_duplicate_rule_name_candidates,
    custom_drc_rule_without_constraint_candidates,
    excluded_custom_drc_rule_candidates,
    ignored_custom_drc_rule_candidates,
    text_variable_custom_drc_rule_candidates,
)
from .pcb_hole_to_hole_clearance_minimum_review import hole_to_hole_clearance_minimum_candidates
from .pcb_mask_expansion_review import mask_expansion_candidates
from .pcb_mechanical_edge_clearance import mechanical_edge_rule_coverage_candidates
from .pcb_microvia_diameter_minimum_review import microvia_diameter_minimum_candidates
from .pcb_microvia_drill_minimum_review import microvia_drill_minimum_candidates
from .pcb_netclass_annular_floor_review import netclass_annular_floor_candidates
from .pcb_netclass_annulus_review import netclass_annulus_candidates
from .pcb_netclass_clearance_review import netclass_clearance_candidates
from .pcb_netclass_diameter_review import netclass_diameter_candidates
from .pcb_netclass_diff_pair_gap_review import netclass_diff_pair_gap_candidates
from .pcb_netclass_diff_pair_via_gap_review import netclass_diff_pair_via_gap_candidates
from .pcb_netclass_diff_pair_width_review import netclass_diff_pair_width_candidates
from .pcb_netclass_drill_review import netclass_drill_candidates
from .pcb_netclass_microvia_annular_floor_review import netclass_microvia_annular_floor_candidates
from .pcb_netclass_microvia_diameter_review import netclass_microvia_diameter_candidates
from .pcb_netclass_reference_review import undefined_netclass_candidates
from .pcb_netclass_width_review import netclass_width_candidates
from .pcb_paste_aperture_review import paste_aperture_candidates
from .pcb_paste_margin_review import paste_margin_candidates
from .pcb_paste_ratio_review import paste_ratio_candidates
from .pcb_physical_clearance_rule_review import physical_clearance_rule_candidates
from .pcb_physical_hole_rule_review import physical_hole_clearance_rule_candidates
from .pcb_silkscreen_clearance_minimum_review import silkscreen_clearance_minimum_candidates
from .pcb_silkscreen_text_height_minimum_review import silkscreen_text_height_minimum_candidates
from .pcb_silkscreen_text_thickness_minimum_review import (
    silkscreen_text_thickness_minimum_candidates,
)
from .pcb_solder_mask_web_minimum_review import solder_mask_web_minimum_candidates
from .pcb_thermal_spoke_minimum_review import thermal_spoke_minimum_candidates
from .pcb_track_preset_floor_review import track_preset_floor_candidates
from .pcb_track_width_minimum_review import track_width_minimum_candidates
from .pcb_via_annular_width_review import via_annular_width_minimum_candidates
from .pcb_via_diameter_review import via_diameter_minimum_candidates
from .pcb_via_preset_annular_floor_review import via_preset_annular_floor_candidates
from .pcb_via_preset_annulus_review import via_preset_annulus_candidates
from .pcb_via_preset_floor_review import via_preset_floor_candidates
from .pcb_zone_clearance_review import zone_clearance_candidates
from .pcb_zone_fill_mode_review import zone_fill_mode_candidates
from .pcb_zone_hatch_review import hatch_zone_candidates
from .pcb_zone_island_area_review import zone_island_area_candidates
from .pcb_zone_island_removal_review import zone_island_removal_candidates
from .pcb_zone_pad_connection_review import zone_pad_connection_candidates
from .pcb_zone_priority_review import zone_priority_candidates
from .pcb_zone_thermal_gap_review import zone_thermal_gap_candidates
from .pcb_zone_thermal_width_review import zone_thermal_width_candidates
from .pcb_zone_thickness_review import zone_thickness_candidates
from .project_models import ProjectConfig
from .source_state_models import SourceHashInventory


def collect_pcb_rule_candidates(
    root: Path,
    config: ProjectConfig,
    policy: DesignLintPolicy,
    source_hashes: SourceHashInventory,
    native_summary: Path,
) -> tuple[tuple[Candidate, ...], tuple[Candidate, ...]]:
    mechanical_edge_rule_candidates = mechanical_edge_rule_coverage_candidates(
        root,
        config,
        policy,
        source_hashes,
        native_summary,
    )
    silkscreen_clearance_rule_candidates = silkscreen_clearance_minimum_candidates(
        root,
        config,
        policy,
        source_hashes,
        native_summary,
    )
    pcb_dru_rule_candidates = (
        *mechanical_edge_rule_candidates,
        *silkscreen_clearance_rule_candidates,
        *ignored_custom_drc_rule_candidates(root, config, source_hashes),
        *excluded_custom_drc_rule_candidates(root, config, source_hashes),
        *text_variable_custom_drc_rule_candidates(root, config, source_hashes),
        *custom_drc_rule_without_constraint_candidates(root, config, source_hashes),
        *custom_drc_duplicate_rule_name_candidates(root, config, source_hashes),
        *custom_drc_casefold_rule_name_collision_candidates(root, config, source_hashes),
        *custom_drc_conflicting_severity_candidates(root, config, source_hashes),
    )
    pcb_native_drc_candidates = (
        *undefined_netclass_candidates(root, config, source_hashes),
        *netclass_width_candidates(root, config, source_hashes),
        *netclass_annulus_candidates(root, config, source_hashes),
        *netclass_drill_candidates(root, config, source_hashes),
        *netclass_annular_floor_candidates(root, config, source_hashes),
        *netclass_microvia_annular_floor_candidates(root, config, source_hashes),
        *netclass_diameter_candidates(root, config, source_hashes),
        *netclass_microvia_diameter_candidates(root, config, source_hashes),
        *netclass_diff_pair_width_candidates(root, config, source_hashes),
        *netclass_diff_pair_gap_candidates(root, config, source_hashes),
        *netclass_diff_pair_via_gap_candidates(root, config, source_hashes),
        *netclass_clearance_candidates(root, config, source_hashes),
        *copper_stack_candidates(root, config, policy, source_hashes),
        *board_thickness_candidates(root, config, policy, source_hashes),
        *connection_width_minimum_candidates(root, config, policy, source_hashes),
        *thermal_spoke_minimum_candidates(root, config, policy, source_hashes),
        *zone_thickness_candidates(root, config, policy, source_hashes),
        *zone_pad_connection_candidates(root, config, policy, source_hashes),
        *zone_priority_candidates(root, config, policy, source_hashes),
        *zone_island_removal_candidates(root, config, policy, source_hashes),
        *zone_fill_mode_candidates(root, config, policy, source_hashes),
        *zone_island_area_candidates(root, config, policy, source_hashes),
        *zone_clearance_candidates(root, config, policy, source_hashes),
        *hatch_zone_candidates(root, config, policy, source_hashes),
        *zone_thermal_gap_candidates(root, config, policy, source_hashes),
        *zone_thermal_width_candidates(root, config, policy, source_hashes),
        *clearance_minimum_candidates(root, config, policy, source_hashes),
        *copper_edge_clearance_minimum_candidates(root, config, policy, source_hashes),
        *copper_hole_clearance_minimum_candidates(root, config, policy, source_hashes),
        *hole_to_hole_clearance_minimum_candidates(root, config, policy, source_hashes),
        *physical_clearance_rule_candidates(root, config, policy, source_hashes, native_summary),
        *physical_hole_clearance_rule_candidates(
            root, config, policy, source_hashes, native_summary
        ),
        *creepage_rule_candidates(root, config, policy, source_hashes, native_summary),
        *paste_aperture_candidates(root, config, policy, source_hashes),
        *paste_margin_candidates(root, config, policy, source_hashes),
        *paste_ratio_candidates(root, config, policy, source_hashes),
        *mask_expansion_candidates(root, config, policy, source_hashes),
        *solder_mask_web_minimum_candidates(root, config, policy, source_hashes),
        *silkscreen_text_height_minimum_candidates(root, config, policy, source_hashes),
        *silkscreen_text_thickness_minimum_candidates(root, config, policy, source_hashes),
        *plated_hole_drill_minimum_candidates(root, config, policy, source_hashes),
        *microvia_drill_minimum_candidates(root, config, policy, source_hashes),
        *microvia_diameter_minimum_candidates(root, config, policy, source_hashes),
        *track_preset_floor_candidates(root, config, source_hashes),
        *diff_pair_preset_width_floor_candidates(root, config, source_hashes),
        *diff_pair_preset_gap_floor_candidates(root, config, source_hashes),
        *track_width_minimum_candidates(root, config, policy, source_hashes),
        *via_annular_width_minimum_candidates(root, config, policy, source_hashes),
        *via_preset_annulus_candidates(root, config, source_hashes),
        *via_preset_floor_candidates(root, config, source_hashes),
        *via_preset_annular_floor_candidates(root, config, source_hashes),
        *via_diameter_minimum_candidates(root, config, policy, source_hashes),
        *ignored_core_native_drc_check_candidates(root, config, source_hashes),
        *ignored_dfm_native_drc_check_candidates(root, config, source_hashes),
        *ignored_warning_default_native_drc_check_candidates(root, config, source_hashes),
        *warning_core_native_drc_check_candidates(root, config, source_hashes),
        *warning_dfm_native_drc_check_candidates(root, config, source_hashes),
        *downgraded_signal_integrity_drc_check_candidates(root, config, source_hashes),
        *downgraded_electrical_drc_check_candidates(root, config, source_hashes),
        *downgraded_miscellaneous_drc_check_candidates(root, config, source_hashes),
        *source_bound_pcb_drc_exclusion_candidates(root, config, source_hashes),
    )
    return pcb_dru_rule_candidates, pcb_native_drc_candidates
