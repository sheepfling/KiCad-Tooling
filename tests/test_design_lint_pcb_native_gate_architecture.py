"""Keep the PCB signal-path rule tag tied to its exact-native DRC cases."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog

pytestmark = [pytest.mark.design_lint, pytest.mark.catalog_lint, pytest.mark.architecture]


def test_pcb_signal_path_rule_selects_native_fault_control_case() -> None:
    rule = next(
        entry for entry in rule_catalog().rules if entry.rule_id == "pcb.signal_path_rule_coverage"
    )
    native_fixture = "KICAD_RUN_NATIVE_PCB_FIXTURES"
    native_test = (
        "tests.test_pcb_signal_path_native.test_native_signal_path_drc_faults_are_repeatable"
    )

    assert native_fixture in rule.required_native_fixtures
    assert native_test in rule.fault_fixtures
    assert native_test in rule.valid_control_fixtures


@pytest.mark.rule_gate_integrity
def test_pcb_decoupling_rule_selects_layer_aware_native_fault_control_case() -> None:
    rule = next(
        entry for entry in rule_catalog().rules if entry.rule_id == "pcb.decoupling_proximity"
    )
    native_fixture = "KICAD_RUN_NATIVE_PCB_FIXTURES"
    native_test = (
        "tests.test_pcb_decoupling_native_fixture_lane."
        "test_native_decoupling_controls_on_supported_kicad"
    )

    assert native_fixture in rule.required_native_fixtures
    assert native_test in rule.fault_fixtures
    assert native_test in rule.valid_control_fixtures


@pytest.mark.rule_gate_integrity
def test_switching_regulator_coverage_rule_selects_exact_native_inventory_case() -> None:
    rule = next(
        entry
        for entry in rule_catalog().rules
        if entry.rule_id == "pcb.switching_regulator_loop_map_coverage"
    )
    native_fixture = "KICAD_RUN_NATIVE_SWITCHING_REGULATOR_LOOP_MAP_FIXTURES"
    native_test = (
        "tests.test_pcb_switching_regulator_loop_map_coverage_native."
        "test_native_switching_regulator_pin_inventory_and_map_coverage"
    )

    assert native_fixture in rule.required_native_fixtures
    assert native_test in rule.fault_fixtures
    assert native_test in rule.valid_control_fixtures


@pytest.mark.rule_gate_integrity
def test_power_pin_width_map_rule_selects_its_exact_native_netlist_case() -> None:
    rule = next(
        entry
        for entry in rule_catalog().rules
        if entry.rule_id == "pcb.power_pin_net_track_width_map_coverage"
    )
    native_fixture = "KICAD_RUN_NATIVE_POWER_PIN_WIDTH_MAP_FIXTURES"
    native_test = (
        "tests.test_pcb_power_pin_track_width_map_coverage_native."
        "test_native_power_pin_nets_prompt_without_map_and_clear_when_mapped"
    )

    assert native_fixture in rule.required_native_fixtures
    assert native_test in rule.fault_fixtures
    assert native_test in rule.valid_control_fixtures


@pytest.mark.rule_gate_integrity
def test_named_return_width_map_rule_selects_its_exact_native_netlist_case() -> None:
    rule = next(
        entry
        for entry in rule_catalog().rules
        if entry.rule_id == "pcb.named_return_net_track_width_map_coverage"
    )
    native_fixture = "KICAD_RUN_NATIVE_NAMED_RETURN_WIDTH_MAP_FIXTURES"
    native_test = (
        "tests.test_pcb_named_supply_track_width_map_coverage_native."
        "test_passive_connector_supply_net_needs_width_map_review"
    )

    assert native_fixture in rule.required_native_fixtures
    assert native_test in rule.fault_fixtures
    assert native_test in rule.valid_control_fixtures
