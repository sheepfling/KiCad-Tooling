"""Expected markers for focused pcb lint suites."""

from types import MappingProxyType

PYTEST_NATIVE_LINT_SUITES = MappingProxyType(
    {
        "test_fabrication_connectivity_native.py": frozenset({"evidence_lint", "pcb_lint"}),
        "test_fabrication_mask_coverage_native.py": frozenset({"evidence_lint", "pcb_lint"}),
        "test_fabrication_paste_coverage_native.py": frozenset({"evidence_lint", "pcb_lint"}),
        "test_fabrication_paste_area_minimums_native.py": frozenset({"evidence_lint", "pcb_lint"}),
        "test_fabrication_land_coverage_native.py": frozenset({"evidence_lint", "pcb_lint"}),
        "test_fabrication_smd_land_native.py": frozenset({"evidence_lint", "pcb_lint"}),
        "test_fabrication_contact_layers_native.py": frozenset({"evidence_lint", "pcb_lint"}),
        "test_fabrication_excellon_end_marker.py": frozenset({"evidence_lint", "pcb_lint"}),
        "test_fabrication_gerber_end_marker.py": frozenset({"evidence_lint", "pcb_lint"}),
        "test_fabrication_gerber_command_validation.py": frozenset({"evidence_lint", "pcb_lint"}),
        "test_fabrication_gerber_aperture_values.py": frozenset({"evidence_lint", "pcb_lint"}),
        "test_fabrication_cross_kind_drill_native.py": frozenset({"evidence_lint", "pcb_lint"}),
        "test_fabrication_via_binding_native.py": frozenset({"evidence_lint", "pcb_lint"}),
        "test_electrical_test_access_evidence.py": frozenset({"evidence_lint", "pcb_lint"}),
        "test_pcb_reference_plane_native_fixture_lane.py": frozenset(
            {"pcb_lint", "return_path_lint"}
        ),
        "test_pcb_switching_loop_native_fixture_lane.py": frozenset(
            {"pcb_lint", "return_path_lint"}
        ),
        "test_pcb_switching_loop_geometry.py": frozenset({"pcb_lint", "return_path_lint"}),
        "test_pcb_switching_loop_routes.py": frozenset({"pcb_lint", "return_path_lint"}),
        "test_pcb_return_path_native_fixture_lane.py": frozenset({"pcb_lint", "return_path_lint"}),
        "test_pcb_access_fixture_lane.py": frozenset({"pcb_lint"}),
        "test_pcb_touch_pad_clearance.py": frozenset({"pcb_lint"}),
        "test_design_lint_determinism_pcb_touch_pad_clearance.py": frozenset({"pcb_lint"}),
        "test_design_lint_determinism_pcb_required_fitted_reference.py": frozenset({"pcb_lint"}),
        "test_design_lint_determinism_pcb_board_only.py": frozenset({"pcb_lint"}),
        "test_design_lint_determinism_pcb_dnp.py": frozenset({"pcb_lint"}),
        "test_design_lint_determinism_pcb_value.py": frozenset({"pcb_lint"}),
        "test_design_lint_determinism_pcb_pad_net.py": frozenset({"pcb_lint"}),
        "test_pcb_touch_pad_clearance_native.py": frozenset({"pcb_lint"}),
        "test_pcb_track_angle_rule_coverage.py": frozenset({"pcb_lint"}),
        "test_pcb_track_angle_native_fixture_lane.py": frozenset({"pcb_lint"}),
        "test_pcb_track_angle_geometry.py": frozenset({"pcb_lint"}),
        "test_pcb_track_angle_unmapped_acute.py": frozenset({"pcb_lint"}),
        "test_pcb_track_angle_unmapped_right.py": frozenset({"pcb_lint"}),
        "test_pcb_track_angle_geometry_native_fixture_lane.py": frozenset({"pcb_lint"}),
        "test_design_lint_mcp_parity_pcb_track_angle.py": frozenset({"pcb_lint", "parity_lint"}),
        "test_pcb_dru_duplicate_rule_names_native.py": frozenset({"pcb_lint", "evidence_lint"}),
        "test_pcb_dru_conflicting_severities_native.py": frozenset({"pcb_lint", "evidence_lint"}),
        "test_pcb_dru_unknown_constraint_native.py": frozenset({"pcb_lint", "evidence_lint"}),
        "test_pcb_dru_unknown_disallow_object_native.py": frozenset({"pcb_lint", "evidence_lint"}),
        "test_pcb_warning_default_drc_ignored_native.py": frozenset({"pcb_lint", "evidence_lint"}),
        "test_pcb_drc_unknown_severity_key_native.py": frozenset({"pcb_lint", "evidence_lint"}),
        "test_pcb_drc_invalid_severity_value_native.py": frozenset({"pcb_lint", "evidence_lint"}),
        "test_pcb_drc_nonstring_severity_value_native.py": frozenset({"pcb_lint", "evidence_lint"}),
        "test_ci_hosted_pcb_fixture_schedule.py": frozenset({"pcb_lint", "return_path_lint"}),
        "test_pcb_duplicate_object_uuid.py": frozenset({"pcb_lint", "evidence_lint"}),
        "test_pcb_duplicate_object_uuid_native.py": frozenset({"pcb_lint", "evidence_lint"}),
        "test_design_lint_mcp_parity_pcb_duplicate_object_uuid.py": frozenset(
            {"pcb_lint", "parity_lint"}
        ),
        "test_design_lint_determinism_pcb_duplicate_object_uuid.py": frozenset(
            {"pcb_lint", "evidence_lint"}
        ),
    }
)
