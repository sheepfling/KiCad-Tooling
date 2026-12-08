"""Focused pytest nodes for opt-in near-right-angle corner review."""

from __future__ import annotations

PCB_TRACK_ANGLE_UNMAPPED_RIGHT_RULE_NODE_CASES = (
    (
        "pcb.unmapped_right_angle_track_corner_review",
        "tests/test_pcb_track_angle_unmapped_right.py::test_unmapped_right_angle_corner_is_source_bound_and_localized",
    ),
    (
        "pcb.unmapped_right_angle_track_corner_review",
        "tests/test_pcb_track_angle_unmapped_right.py::test_right_angle_tolerance_is_inclusive_and_uses_millidegrees",
    ),
    (
        "pcb.unmapped_right_angle_track_corner_review",
        "tests/test_pcb_track_angle_unmapped_right.py::test_authored_angle_map_suppresses_near_right_angle_scope_prompt",
    ),
    (
        "pcb.unmapped_right_angle_track_corner_review",
        "tests/test_pcb_track_angle_unmapped_right.py::test_arc_and_nonreciprocal_contacts_are_skipped",
    ),
    (
        "pcb.unmapped_right_angle_track_corner_review",
        "tests/test_pcb_track_angle_unmapped_right.py::test_right_angle_review_is_opt_in_and_missing_or_unsupported_evidence_is_incomplete",
    ),
    (
        "pcb.unmapped_right_angle_track_corner_review",
        "tests/test_pcb_track_angle_unmapped_right.py::test_right_angle_override_can_block_or_be_disabled_per_project",
    ),
    (
        "pcb.unmapped_right_angle_track_corner_review",
        "tests/test_pcb_track_angle_unmapped_right.py::test_right_angle_metamorphic_translation_and_order_preserve_measurement",
    ),
    (
        "pcb.unmapped_right_angle_track_corner_review",
        "tests/test_pcb_track_angle_geometry_mcp_parity.py::test_unmapped_right_angle_corner_finding_matches_cli_and_mcp",
    ),
    (
        "pcb.unmapped_right_angle_track_corner_review",
        "tests/test_design_lint_architecture_pcb_track_angle_unmapped_acute.py::test_right_angle_rule_owner_and_scan_are_explicit",
    ),
    (
        "pcb.unmapped_right_angle_track_corner_review",
        "tests/test_pcb_track_angle_geometry_native_fixture_lane.py::test_native_unmapped_right_angle_is_found_without_explicit_angle_rule",
    ),
)
