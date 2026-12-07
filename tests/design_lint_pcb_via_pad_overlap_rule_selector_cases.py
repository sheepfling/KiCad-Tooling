"""Focused pytest nodes for native via-drill and SMD-pad overlap review."""

from __future__ import annotations

PCB_VIA_PAD_OVERLAP_RULE_NODE_CASES = (
    (
        "pcb.via_pad_overlap_review",
        "tests/test_pcb_via_pad_overlap.py::test_overlap_candidate_carries_source_receipts_and_review_semantics",
    ),
    (
        "pcb.via_pad_overlap_review",
        "tests/test_pcb_via_pad_overlap.py::test_no_overlap_is_quiet_and_observation_order_does_not_change_candidates",
    ),
    (
        "pcb.via_pad_overlap_review",
        "tests/test_pcb_via_pad_overlap.py::test_schema_24_requires_overlap_inventory_and_schema_23_remains_readable",
    ),
    (
        "pcb.via_pad_overlap_review",
        "tests/test_pcb_via_pad_overlap.py::test_via_pad_review_is_opt_in_and_can_be_configured_per_project",
    ),
    (
        "pcb.via_pad_overlap_review",
        "tests/test_pcb_via_pad_overlap.py::test_unsupported_native_version_and_missing_capture_are_incomplete",
    ),
    (
        "pcb.via_pad_overlap_review",
        "tests/test_pcb_via_pad_overlap.py::test_enabled_scan_reports_capture_failure_and_default_off_skips_capture",
    ),
    (
        "pcb.via_pad_overlap_review",
        "tests/test_design_lint_mcp_parity_pcb_via_pad_overlap.py::test_via_pad_overlap_review_matches_cli_and_mcp",
    ),
    (
        "pcb.via_pad_overlap_review",
        "tests/test_pcb_via_pad_overlap_native_fixture_lane.py::test_native_fault_and_control_are_source_bound",
    ),
)
