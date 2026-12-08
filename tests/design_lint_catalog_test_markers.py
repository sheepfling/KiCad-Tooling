"""Pytest modules owned by catalog and lint-policy checks."""

from __future__ import annotations

CATALOG_LINT_TEST_MODULES = frozenset(
    {
        "tests/test_design_lint_backlog.py",
        "tests/test_design_lint_catalog_documentation.py",
        "tests/test_design_lint_catalog.py",
        "tests/test_design_lint_default_mode_policy.py",
        "tests/test_design_lint_catalog_fixtures.py",
        "tests/test_design_lint_catalog_reachability.py",
        "tests/test_lint_tag_selection_catalog.py",
        "tests/test_design_lint_architecture_catalog.py",
        "tests/test_design_lint_field_maturity.py",
        "tests/test_design_lint_field_evidence_sources.py",
        "tests/test_design_lint_fixture_reachability.py",
        "tests/test_design_lint_architecture_theme_suites.py",
        "tests/test_design_lint_architecture_pcb_mechanical_edge.py",
        "tests/test_design_lint_architecture_pcb_differential_pair_unmapped.py",
        "tests/test_design_lint_architecture_pcb_drc_exact_net_scope.py",
        "tests/test_design_lint_architecture_pcb_drc_exact_netclass_scope.py",
        "tests/test_design_lint_architecture_pcb_drc_exact_reference_scope.py",
        "tests/test_design_lint_architecture_pcb_drc_exact_reference_pad_scope.py",
        "tests/test_design_lint_native_gate_architecture.py",
        "tests/test_design_lint_native_fixture_inventory_architecture.py",
        "tests/test_design_lint_architecture_pytest_markers.py",
        "tests/test_design_lint_architecture_pytest_collection.py",
        "tests/test_design_lint_architecture_rule_selectors.py",
        "tests/test_design_lint_architecture_component_supply_voltage_range.py",
        "tests/test_design_lint_architecture_pcb_track_angle_unmapped_acute.py",
        "tests/test_design_lint_architecture_ic_decoupling_map_coverage.py",
        "tests/test_design_lint_architecture_power_input_coverage.py",
        "tests/test_design_lint_power_native_gate_architecture.py",
        "tests/test_design_lint_architecture_pcb_dru_rule_selectors.py",
        "tests/test_design_lint_architecture_pcb_dru_unknown_disallow_object.py",
        "tests/test_design_lint_architecture_pcb_dru_empty_disallow.py",
        "tests/test_design_lint_architecture_pcb_source_integrity.py",
        "tests/test_design_lint_architecture_serial_endpoint_role_collision.py",
        "tests/test_design_lint_architecture_named_rail_protocols.py",
        "tests/test_design_lint_architecture_signal_divider.py",
        "tests/test_design_lint_jtag_tdo_output_sharing_architecture.py",
    }
)
