"""Synthetic netlist inputs for catalog reachability."""

from __future__ import annotations

import tests.component_peer_pin_support as _component_peer_pin_support
import tests.component_peer_power_input_support as _component_peer_power_input_support
import tests.design_lint_fixtures as _tests_design_lint_fixtures
import tests.design_lint_fixtures.catalog_reachability_generic_peer_power as _generic_peer_power
import tests.design_lint_fixtures.component_peer_pin_all_open as _component_peer_pin_all_open
import tests.design_lint_fixtures.component_return_domains as _component_return_domains
import tests.design_lint_fixtures.connector_return_supply as _connector_return_supply_fixtures
import tests.design_lint_fixtures.i2c_signal_label as _i2c_signal_label_fixtures
import tests.design_lint_fixtures.power_input_paths as _power_input_paths
import tests.design_lint_fixtures.power_pin_net_roles as _power_pin_net_roles
import tests.design_lint_fixtures.repeated_signal_pin_functions as _repeated_signal_pin_fixtures
import tests.test_can_excess_termination as _tests_test_can_excess_termination
import tests.test_led_output_heuristics as _tests_test_led_output_heuristics
import tests.usb_data_path_support as _usb_data_path_support
import tests.usb_peer_reference_support as _usb_peer_reference_support
from kicad_tooling.hwrepo.models import (
    NetlistContract,
)


def catalog_netlist_cases() -> tuple[NetlistContract, ...]:
    """Build synthetic native netlist cases."""
    component_pins = NetlistContract(
        components={},
        nets={"DATA": ("J1.2",)},
        component_symbols={"J1": "Synthetic:Port"},
        pin_functions={"J1.1": "VCC", "J1.2": "TX", "J1.3": "GND"},
    )
    unroled_return_labels = NetlistContract(
        components={},
        nets={"USB_GND": ("J1.7",), "SERIAL_RETURN": ("J2.7",)},
        component_symbols={"J1": "Synthetic:DB9-A", "J2": "Synthetic:DB9-B"},
        pin_functions={"J1.7": "7", "J2.7": "7"},
    )
    numbered_power_rails = NetlistContract(
        components={},
        nets={"+5V_1": ("J1.1",), "5V-2": ("J2.1",)},
        component_symbols={"J1": "Synthetic:PowerIn", "J2": "Synthetic:PowerOut"},
        pin_functions={"J1.1": "1", "J2.1": "1"},
    )
    no_can_assignments = _tests_design_lint_fixtures.can_netlist().model_copy(update={"nets": {}})
    cases = (
        _tests_design_lint_fixtures.observed(),
        _tests_design_lint_fixtures.generic_connector_power_input_netlist(),
        _tests_design_lint_fixtures.generic_connector_power_output_netlist(),
        *_generic_peer_power.generic_peer_power_netlists(),
        _tests_design_lint_fixtures.connector_capacitor_only_netlist(),
        _power_input_paths.source_path_netlist(wrong_rail=True),
        _component_peer_pin_all_open.generic_component_peer_netlist(),
        _component_peer_pin_all_open.generic_component_peer_mixed_netlist(),
        _component_peer_pin_support.peer_component_pin_netlist(
            references=("U1", "U2", "U3"),
            pin_nets=("DATA_A", "DATA_A", "DATA_B"),
            default_symbol="Synthetic:GenericPeer",
            pin_electrical_types=("passive", "passive", "passive"),
            pin_function="Pin_2",
        ),
        unroled_return_labels,
        numbered_power_rails,
        _connector_return_supply_fixtures.return_pin_positive_rail_netlist(),
        component_pins,
        _tests_design_lint_fixtures.unconnected_component_power_pins(),
        _tests_design_lint_fixtures.ic_power_decoupling_fixture(),
        _tests_design_lint_fixtures.led_rail_bridge_netlist(),
        _tests_test_led_output_heuristics.output_led_netlist(),
        _tests_design_lint_fixtures.repeated_component_supply_pins(),
        _component_return_domains.component_return_pin_domains(),
        _usb_data_path_support.usb_inline_component_netlist(),
        _repeated_signal_pin_fixtures.repeated_signal_pin_component(),
        _repeated_signal_pin_fixtures.repeated_signal_pin_with_unassigned_member(),
        _repeated_signal_pin_fixtures.repeated_signal_pin_split_assignments_with_open_member(),
        _tests_design_lint_fixtures.peer_component_power_pins(),
        _component_peer_power_input_support.generic_peer_power_input_netlist(),
        _component_peer_power_input_support.named_peer_power_input_netlist(),
        _component_peer_power_input_support.named_peer_power_input_netlist(
            assignments=("SYNTHETIC_RAIL_A", "SYNTHETIC_RAIL_B")
        ),
        _component_peer_power_input_support.named_peer_power_input_netlist(
            assignments=(None, None)
        ),
        *_power_pin_net_roles.catalog_reachability_netlists(),
        no_can_assignments,
        _i2c_signal_label_fixtures.i2c_signal_same_net_netlist(),
        _tests_design_lint_fixtures.can_peer_netlist(divergent_peer=True),
        _tests_test_can_excess_termination._can_netlist_with_direct_terminators(
            ("108R", "120R", "132R")
        ),
        _usb_peer_reference_support.usb_peer_netlist(),
    )
    return cases
