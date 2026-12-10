"""Keep connector power and return regressions selectable by theme markers."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.architecture


def _collect_for_expression(
    expression: str, *test_modules: str
) -> subprocess.CompletedProcess[str]:
    root = Path(__file__).resolve().parents[1]
    environment = os.environ.copy()
    environment.pop("KICAD_TEMPLATE_ROOT", None)
    return subprocess.run(
        (
            sys.executable,
            "-I",
            "-m",
            "pytest",
            "-q",
            "--collect-only",
            "-m",
            expression,
            *test_modules,
        ),
        cwd=root,
        env=environment,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )


def _collect_for_marker(marker: str, *test_modules: str) -> subprocess.CompletedProcess[str]:
    return _collect_for_expression(f"design_lint and connector_lint and {marker}", *test_modules)


def test_connector_supply_suites_are_selected_by_power_marker() -> None:
    result = _collect_for_marker(
        "power_lint",
        "tests/test_design_lint_connector_power_pins.py",
        "tests/test_connector_supply_peer_coverage.py",
        "tests/test_connector_supply_domain_net_sharing.py",
        "tests/test_design_lint_mcp_parity_connector_supply_domains.py",
        "tests/test_connector_peer_scope.py",
    )

    assert result.returncode == 0, result.stdout + result.stderr
    for node in (
        "tests/test_design_lint_connector_power_pins.py::test_supply_pins_across_connector_symbols_need_review",
        "tests/test_connector_supply_peer_coverage.py::test_reviewed_supply_domains_compare_generic_contacts_across_symbols",
        "tests/test_connector_supply_domain_net_sharing.py::test_distinct_mapped_supply_domains_on_one_net_prompt_review",
        "tests/test_design_lint_mcp_parity_connector_supply_domains.py::test_mapped_supply_domain_rule_matches_between_cli_and_mcp",
        "tests/test_connector_peer_scope.py::test_peer_assignment_groups_scope_generic_pins_but_keep_return_review_global",
    ):
        assert node in result.stdout


def test_connector_peer_scope_cases_are_selected_by_return_marker() -> None:
    result = _collect_for_marker("return_path_lint", "tests/test_connector_peer_scope.py")

    assert result.returncode == 0, result.stdout + result.stderr
    for node in (
        "tests/test_connector_peer_scope.py::test_peer_assignment_scope_report_is_stable_under_input_reordering",
        "tests/test_connector_peer_scope.py::test_peer_assignment_groups_scope_generic_pins_but_keep_return_review_global",
        "tests/test_connector_peer_scope.py::test_peer_groups_scope_generic_pins_while_mapped_returns_remain_global",
    ):
        assert node in result.stdout


def test_connector_power_and_return_heuristics_have_focused_selectors() -> None:
    power = _collect_for_marker(
        "power_lint",
        "tests/test_connector_footprint_named_power_input_divergence.py",
        "tests/test_connector_mapped_interface_other_named_rail.py",
        "tests/test_connector_mapped_interface_power_contact_unassigned.py",
        "tests/test_connector_mapped_interface_shield_on_supply_rail.py",
        "tests/test_connector_mapped_interface_signal_on_named_rail.py",
        "tests/test_connector_mapped_interface_supply_on_return_net.py",
        "tests/test_connector_supply_scope.py",
        "tests/test_design_lint_determinism_mapped_interface_supply_on_return_net.py",
        "tests/test_connector_mapped_interface_shield_on_supply_rail_native_fixture_lane.py",
    )
    assert power.returncode == 0, power.stdout + power.stderr
    for node in (
        "tests/test_connector_footprint_named_power_input_divergence.py::test_named_power_input_on_different_nets_is_reviewed_with_a_common_anchor",
        "tests/test_connector_mapped_interface_power_contact_unassigned.py::test_open_generic_mapped_supply_contact_requests_review",
        "tests/test_connector_mapped_interface_shield_on_supply_rail.py::test_mapped_shield_on_supply_label_requests_review",
        "tests/test_connector_supply_scope.py::test_split_supply_in_one_reviewed_group_prompts_and_separate_group_is_scoped",
    ):
        assert node in power.stdout

    returns = _collect_for_marker(
        "return_path_lint",
        "tests/test_connector_mapped_interface_other_named_rail.py",
        "tests/test_connector_mapped_interface_power_contact_unassigned.py",
        "tests/test_connector_mapped_interface_shield_on_return_net.py",
        "tests/test_connector_mapped_interface_shield_unassigned.py",
        "tests/test_connector_mapped_shield_signal_sharing.py",
        "tests/test_connector_mapped_signal_return_sharing.py",
        "tests/test_connector_mapped_interface_supply_on_return_net.py",
        "tests/test_connector_split_return_peers.py",
        "tests/test_connector_split_return_peers_native.py",
        "tests/test_connector_peer_pin_coverage.py",
        "tests/test_connector_mapped_interface_shield_on_return_net_native_fixture_lane.py",
        "tests/test_design_lint_determinism_mapped_interface_shield_on_return_net.py",
    )
    assert returns.returncode == 0, returns.stdout + returns.stderr
    for node in (
        "tests/test_connector_mapped_interface_shield_on_return_net.py::test_mapped_shield_on_return_label_requests_review",
        "tests/test_connector_mapped_interface_supply_on_return_net.py::test_generic_mapped_supply_on_return_label_requests_review",
        "tests/test_connector_split_return_peers.py::test_four_peer_connectors_with_two_split_return_pins_are_reviewed",
        "tests/test_connector_peer_pin_coverage.py::test_split_meaningful_returns_are_reported_and_counted",
    ):
        assert node in returns.stdout


def test_generic_interface_lints_have_a_focused_selector() -> None:
    unit_modules = (
        "tests/test_can_generic_connector_pair_review.py",
        "tests/test_debug_generic_connector_pair_review.py",
        "tests/test_ethernet_generic_connector_pair_review.py",
        "tests/test_i2c_generic_connector_pair_review.py",
        "tests/test_i3c_generic_connector_pair_review.py",
        "tests/test_rs485_generic_connector_pair_review.py",
        "tests/test_serial_generic_connector_pair_review.py",
        "tests/test_spi_generic_connector_triad_review.py",
        "tests/test_usb_generic_connector_pair_review.py",
    )
    parity_modules = (
        "tests/test_design_lint_mcp_parity_can_generic_connector_pair.py",
        "tests/test_design_lint_mcp_parity_debug_generic_connector_pair.py",
        "tests/test_design_lint_mcp_parity_ethernet_generic_connector_pair.py",
        "tests/test_design_lint_mcp_parity_i2c_generic_connector_pair.py",
        "tests/test_design_lint_mcp_parity_i3c_generic_connector_pair.py",
        "tests/test_design_lint_mcp_parity_rs485_generic_connector_pair.py",
        "tests/test_design_lint_mcp_parity_serial_generic_connector_pair.py",
        "tests/test_design_lint_mcp_parity_spi_generic_connector_triad.py",
        "tests/test_design_lint_mcp_parity_usb_generic_connector_pair.py",
    )
    native_modules = (
        "tests/test_can_generic_connector_native_fixture_lane.py",
        "tests/test_debug_generic_connector_native_fixture_lane.py",
        "tests/test_ethernet_generic_connector_native_fixture_lane.py",
        "tests/test_i2c_generic_connector_native_fixture_lane.py",
        "tests/test_i3c_generic_connector_native_fixture_lane.py",
        "tests/test_rs485_generic_connector_native_fixture_lane.py",
        "tests/test_serial_generic_connector_native_fixture_lane.py",
        "tests/test_spi_generic_connector_native_fixture_lane.py",
        "tests/test_usb_generic_connector_native_fixture_lane.py",
    )
    units = _collect_for_expression(
        "design_lint and interface_lint and not native_kicad and not slow",
        *unit_modules,
    )
    parity = _collect_for_expression(
        "design_lint and interface_lint and parity_lint and not native_kicad",
        *parity_modules,
    )
    native = _collect_for_expression(
        "design_lint and interface_lint and native_kicad and slow",
        *native_modules,
    )

    assert units.returncode == 0, units.stdout + units.stderr
    assert parity.returncode == 0, parity.stdout + parity.stderr
    assert native.returncode == 0, native.stdout + native.stderr
    assert all(f"{module}::" in units.stdout for module in unit_modules)
    assert all(f"{module}::" in parity.stdout for module in parity_modules)
    assert all(f"{module}::" in native.stdout for module in native_modules)
