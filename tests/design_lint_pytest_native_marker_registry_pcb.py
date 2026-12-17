"""Expected markers for focused pcb lint suites."""

from types import MappingProxyType

PYTEST_NATIVE_LINT_SUITES = MappingProxyType(
    {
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
        "test_pcb_thermal_via_native.py": frozenset({"pcb_lint"}),
        "test_pcb_via_diameter_minimum_native.py": frozenset({"pcb_lint"}),
        "test_pcb_clearance_minimum_native.py": frozenset({"pcb_lint"}),
        "test_pcb_copper_stack_native.py": frozenset({"pcb_lint"}),
        "test_pcb_board_thickness_native.py": frozenset({"pcb_lint"}),
        "test_pcb_connection_width_minimum_native.py": frozenset({"pcb_lint"}),
        "test_pcb_thermal_spoke_minimum_native.py": frozenset({"pcb_lint"}),
        "test_pcb_copper_edge_clearance_minimum_native.py": frozenset({"pcb_lint"}),
        "test_pcb_copper_hole_clearance_minimum_native.py": frozenset({"pcb_lint"}),
        "test_pcb_hole_to_hole_clearance_minimum_native.py": frozenset({"pcb_lint"}),
        "test_pcb_silkscreen_clearance_minimum_native.py": frozenset({"pcb_lint"}),
        "test_pcb_solder_mask_web_minimum_native.py": frozenset({"pcb_lint"}),
        "test_pcb_silkscreen_text_height_minimum_native.py": frozenset({"pcb_lint"}),
        "test_pcb_silkscreen_text_thickness_minimum_native.py": frozenset({"pcb_lint"}),
        "test_pcb_dru_duplicate_rule_names_native.py": frozenset({"pcb_lint", "evidence_lint"}),
        "test_pcb_dru_conflicting_severities_native.py": frozenset({"pcb_lint", "evidence_lint"}),
        "test_ci_hosted_pcb_fixture_schedule.py": frozenset({"pcb_lint", "return_path_lint"}),
    }
)
