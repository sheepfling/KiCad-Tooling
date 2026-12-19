"""Build synthetic observations that reach each active catalog rule."""

from __future__ import annotations

import hashlib
from pathlib import Path

import tests.component_peer_pin_support as _component_peer_pin_support
import tests.design_lint_fixtures as _tests_design_lint_fixtures
import tests.design_lint_fixtures.can_line_named_rail as _can_line_named_rail_fixtures
import tests.design_lint_fixtures.connector_mapped_supply_return_net as _mapped_supply_return_net
import tests.design_lint_fixtures.connector_return_domains as _connector_return_domains
import tests.design_lint_fixtures.connector_role_sharing_reachability as _connector_role_sharing_reachability
import tests.design_lint_fixtures.gpio_control_voltage as _gpio_control_voltage_fixtures
import tests.design_lint_fixtures.i2c_addresses as _tests_i2c_address_fixtures
import tests.design_lint_fixtures.i3c_same_net as _i3c_same_net_fixtures
import tests.design_lint_fixtures.i3c_signal_named_rail as _i3c_signal_named_rail_fixtures
import tests.design_lint_fixtures.ic_decoupling as _ic_decoupling_fixtures
import tests.design_lint_fixtures.mosfet_gate_source_bias as _mosfet_gate_source_bias_fixtures
import tests.design_lint_fixtures.mosfet_terminal_same_net as _mosfet_terminal_same_net_fixtures
import tests.design_lint_fixtures.rs485_line_named_rail as _rs485_line_named_rail_fixtures
import tests.design_lint_fixtures.rs485_peer_assignment as _rs485_peer_assignment_fixtures
import tests.design_lint_fixtures.usb_c_cc_endpoint_pairing as _usb_c_cc_endpoint_pairing_fixtures
import tests.design_lint_fixtures.usb_c_cc_named_rail as _usb_c_cc_named_rail_fixtures
import tests.design_lint_fixtures.usb_c_cc_same_net as _usb_c_cc_same_net_fixtures
import tests.design_lint_fixtures.usb_c_sbu_named_rail as _usb_c_sbu_fixture_builder
import tests.design_lint_fixtures.usb_c_sbu_same_net as _usb_c_sbu_same_net_fixture_builders
import tests.design_lint_fixtures.usb_c_sbu_same_net as _usb_c_sbu_same_net_fixtures
import tests.design_lint_fixtures.usb_c_superspeed_lanes as _usb_c_superspeed_lane_fixtures
import tests.external_protection_support as _external_protection_support
import tests.rs485_peer_reference_support as _rs485_peer_reference_support
import tests.test_connector_peer_comparison_scope_singleton as _tests_test_scope_singleton
import tests.test_connector_return_distribution as _tests_test_connector_return_distribution
import tests.test_crystal_networks as _tests_test_crystal_networks
import tests.test_mosfet_gate_connectivity as _tests_test_mosfet_gate_connectivity
import tests.test_open_drain_heuristics as _tests_test_open_drain_heuristics
import tests.test_power_paths as _tests_test_power_paths
import tests.test_rc_filters as _tests_test_rc_filters
import tests.test_regulator_feedback as _tests_test_regulator_feedback
import tests.test_signal_divider_contract as _tests_test_signal_divider_contract
import tests.test_stm32_pin_map as _tests_test_stm32_pin_map
import tests.test_usb_c_ports as _tests_test_usb_c_ports
import tests.usb_data_path_support as _usb_data_path_support
from kicad_tooling.hwrepo.design_lint import candidates, evaluate
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_return_domain_candidates import return_domain_candidates
from kicad_tooling.hwrepo.external_protection import evaluate as evaluate_external_protection
from kicad_tooling.hwrepo.i2c_addressing import scan_i2c_address_map
from kicad_tooling.hwrepo.i2c_pullup_heuristics import i2c_pullup_heuristic_coverage
from kicad_tooling.hwrepo.rs485_peer_reference_scan import scan_rs485_peer_references
from kicad_tooling.hwrepo.serial_participants import SerialPeerRosterContext
from kicad_tooling.hwrepo.stm32_pin_map import parse_cubemx_ioc, stm32_pin_map_mismatches
from kicad_tooling.hwrepo.stm32_pin_map_models import Stm32PinMapCoverageReport
from kicad_tooling.hwrepo.usb_c_ports import UsbCPortRosterContext
from tests.design_lint_fixtures.catalog_reachability import (
    catalog_reachability_rule_ids,
    mapped_connector_rule_ids,
    protocol_peer_candidate_rule_ids,
    usb_c_vbus_and_connector_return_review_rule_ids,
)
from tests.design_lint_fixtures.catalog_reachability_component_joins import component_join_rule_ids
from tests.design_lint_fixtures.catalog_reachability_connector import (
    connector_peer_rule_ids,
    mapped_cross_return_rule_ids,
    mapped_cross_supply_rule_ids,
    mapped_named_return_rule_ids,
    mapped_named_supply_rule_ids,
)
from tests.design_lint_fixtures.catalog_reachability_netlists import catalog_netlist_cases
from tests.design_lint_fixtures.catalog_reachability_pcb import pcb_rule_ids
from tests.design_lint_fixtures.catalog_reachability_pcb_drc_minimums import (
    pcb_drc_minimum_rule_ids,
)
from tests.design_lint_fixtures.catalog_reachability_pcb_settings_extra import (
    additional_pcb_settings_rule_ids,
)
from tests.design_lint_fixtures.catalog_reachability_recent import recent_rule_ids
from tests.design_lint_fixtures.catalog_reachability_reviewed_domains import (
    reviewed_domain_rule_ids,
)
from tests.design_lint_fixtures.catalog_reachability_schematic_property import (
    schematic_name_collision_rule_ids,
    schematic_property_rule_ids,
)
from tests.design_lint_fixtures.catalog_reachability_settings import settings_rule_ids
from tests.design_lint_fixtures.catalog_reachability_topologies import topology_rule_ids
from tests.design_lint_fixtures.component_catalog_reachability import (
    reachable_component_rule_ids,
)
from tests.design_lint_fixtures.open_drain_voltage_reachability import (
    open_drain_voltage_rule_ids,
)
from tests.design_lint_fixtures.unconnected_protocol_reachability import (
    unconnected_protocol_candidate_rule_ids,
)
from tests.electrical_i2c_support import i2c_series_pullup_netlist
from tests.power_sequence_support import (
    power_sequence_map as synthetic_power_sequence_map,
)
from tests.power_sequence_support import (
    power_sequence_netlist as synthetic_power_sequence_netlist,
)
from tests.serial_participant_support import serial_netlist as serial_participant_netlist


def reachable_active_rule_ids() -> set[str]:
    cases = catalog_netlist_cases()
    emitted = {item.rule_id for source in cases for item in candidates(source)}
    emitted.update(additional_pcb_settings_rule_ids())
    emitted.update(
        item.rule_id
        for item in return_domain_candidates(_connector_return_domains.connector_return_domains())
    )
    emitted.update(connector_peer_rule_ids() | schematic_name_collision_rule_ids())
    emitted.update(mapped_named_supply_rule_ids())
    emitted.update(mapped_named_return_rule_ids())
    emitted.update(mapped_cross_return_rule_ids())
    emitted.update(mapped_cross_supply_rule_ids())
    emitted.update(schematic_property_rule_ids())
    mapped_supply_source = _mapped_supply_return_net.mapped_supply_return_net_netlist()
    mapped_supply_report, _ = _mapped_supply_return_net.mapped_supply_return_net_report(
        mapped_supply_source
    )
    emitted.update(item.rule_id for item in mapped_supply_report.findings)
    emitted.update(reviewed_domain_rule_ids())
    emitted.update(unconnected_protocol_candidate_rule_ids())
    emitted.update(protocol_peer_candidate_rule_ids())
    emitted.update(item.rule_id for item in candidates(_mosfet_gate_source_bias_fixtures.netlist()))
    emitted.update(
        item.rule_id
        for item in candidates(
            _mosfet_terminal_same_net_fixtures.mosfet_terminal_same_net_netlist(pair="gate-source")
        )
    )
    emitted.update(
        item.rule_id
        for item in candidates(
            _mosfet_terminal_same_net_fixtures.mosfet_terminal_same_net_netlist(pair="gate-drain")
        )
    )
    emitted.update(
        item.rule_id for item in candidates(_tests_test_mosfet_gate_connectivity.mosfet_netlist())
    )
    emitted.update(
        item.rule_id
        for item in candidates(
            _usb_data_path_support.usb_netlist(fault="missing-dp-resistor"),
            usb_data_path_map=_usb_data_path_support.usb_data_map(),
        )
    )
    emitted.update(
        item.rule_id
        for item in candidates(
            _tests_test_power_paths.power_path_netlist(fault="open-element"),
            power_path_map=_tests_test_power_paths.power_path_map(),
        )
    )
    emitted.update(_ic_decoupling_fixtures.catalog_reachability_rule_ids())
    emitted.update(
        item.rule_id
        for item in candidates(
            synthetic_power_sequence_netlist(fault="open-enable"),
            power_sequence_map=synthetic_power_sequence_map(),
        )
    )
    stm32_ioc = (
        (Path(__file__).resolve().parents[1] / "fixtures/design_lint/stm32-pin-map/valid.ioc")
        .read_bytes()
        .replace(b"PB6.Signal=I2C1_SCL", b"PB6.Signal=I2C1_SDA")
    )
    stm32_map = _tests_test_stm32_pin_map.sample_map()
    stm32_netlist = _tests_test_stm32_pin_map.sample_netlist()
    stm32_ioc_sha256 = hashlib.sha256(stm32_ioc).hexdigest()
    stm32_coverage = Stm32PinMapCoverageReport(
        status="COMPLETE",
        mode="review",
        map_sha256="b" * 64,
        netlist_sha256="a" * 64,
        ioc_source_hashes={stm32_map.ioc_path: stm32_ioc_sha256},
        mapped_pin_count=len(stm32_map.pins),
        excluded_pin_count=len(stm32_map.exclusions),
        mismatches=stm32_pin_map_mismatches(
            stm32_map,
            stm32_netlist,
            parse_cubemx_ioc(stm32_ioc),
            ioc_sha256=stm32_ioc_sha256,
            map_sha256="b" * 64,
            netlist_sha256="a" * 64,
        ),
    )
    emitted.update(
        item.rule_id for item in candidates(stm32_netlist, stm32_pin_map_coverage=stm32_coverage)
    )
    emitted.update(_connector_role_sharing_reachability.connector_role_sharing_rule_ids())
    i2c_pullup_source = i2c_series_pullup_netlist()
    i2c_pullup_coverage = i2c_pullup_heuristic_coverage(
        i2c_pullup_source,
        netlist_sha256="a" * 64,
        source_path="projects/synthetic/electrical.json",
        source_sha256="b" * 64,
        state="not_configured",
    )
    emitted.update(
        item.rule_id
        for item in candidates(
            i2c_pullup_source,
            i2c_pullup_heuristic_coverage=i2c_pullup_coverage,
        )
    )
    emitted.update(component_join_rule_ids())
    emitted.update(topology_rule_ids())
    emitted.update(recent_rule_ids())
    emitted.update(settings_rule_ids())
    emitted.update(pcb_rule_ids())
    emitted.update(pcb_drc_minimum_rule_ids())
    emitted.update(mapped_connector_rule_ids())
    scoped_returns, scoped_coverage = _tests_test_scope_singleton.two_usb_one_serial_return_case(
        common_return=True,
        return_comparison_groups={
            "J1": "usb-returns",
            "J2": "serial-return",
            "J3": "usb-returns",
        },
    )
    scoped_report = _tests_test_scope_singleton._report(scoped_returns, scoped_coverage)
    emitted.update(item.rule_id for item in scoped_report.findings)
    i2c_specification = _tests_i2c_address_fixtures.address_map(
        _tests_i2c_address_fixtures.responder("U1", address=80),
        _tests_i2c_address_fixtures.responder("U2", address=81, strap=False),
    )
    i2c_observed = _tests_i2c_address_fixtures.address_netlist(
        i2c_specification, strap_values={"U1": 1}
    )
    i2c_coverage = scan_i2c_address_map(i2c_specification, i2c_observed, "b" * 64)
    emitted.update(
        item.rule_id for item in candidates(i2c_observed, i2c_address_coverage=i2c_coverage)
    )
    emitted.update(catalog_reachability_rule_ids())
    unreviewed_protection = evaluate_external_protection(
        None,
        _external_protection_support.observed_netlist(),
        _external_protection_support.connector_coverage(),
        "a" * 64,
    )
    emitted.update(
        item.rule_id
        for item in candidates(
            _external_protection_support.observed_netlist(),
            external_protection_coverage=unreviewed_protection,
        )
    )
    mismatched_protection = evaluate_external_protection(
        _external_protection_support.protection_map(),
        _external_protection_support.observed_netlist(fault="protector-wrong-net"),
        _external_protection_support.connector_coverage(),
        "b" * 64,
    )
    emitted.update(
        item.rule_id
        for item in candidates(
            _external_protection_support.observed_netlist(fault="protector-wrong-net"),
            external_protection_coverage=mismatched_protection,
        )
    )
    crystal_fault = _tests_test_crystal_networks.crystal_netlist(c1_value="47pF", c2_value="47pF")
    crystal_report = evaluate(
        "synthetic-crystal",
        _tests_design_lint_fixtures.coach(crystal_fault),
        DesignLintPolicy(crystal_network_map=_tests_test_crystal_networks.crystal_map()),
    )
    emitted.update(item.rule_id for item in crystal_report.findings)
    feedback_result = _tests_test_regulator_feedback.report(
        _tests_test_regulator_feedback.regulator_netlist(fault="upper-resistor-outside-range"),
        _tests_test_regulator_feedback.regulator_feedback_map(),
    )
    emitted.update(item.rule_id for item in feedback_result.findings)
    rc_filter_result = evaluate(
        "synthetic-rc-filter",
        _tests_design_lint_fixtures.coach(
            _tests_test_rc_filters.rc_filter_netlist(capacitor_value="220nF")
        ),
        DesignLintPolicy(rc_filter_map=_tests_test_rc_filters.rc_filter_map()),
    )
    emitted.update(item.rule_id for item in rc_filter_result.findings)
    connector_distribution_result = _tests_test_connector_return_distribution.lint_report(
        ("signal",) * 6 + ("return", "supply", "shield"),
        policy=DesignLintPolicy(
            connector_return_distribution_map=_tests_test_connector_return_distribution.distribution_map()
        ),
    )
    emitted.update(item.rule_id for item in connector_distribution_result.findings)
    emitted.update(reachable_component_rule_ids())
    peer_power_output_result = _component_peer_pin_support.lint_report(
        _component_peer_pin_support.peer_power_output_netlist()
    )
    emitted.update(item.rule_id for item in peer_power_output_result.findings)
    peer_signal_output_result = _component_peer_pin_support.lint_report(
        _component_peer_pin_support.peer_power_output_netlist(
            output_electrical_types=("output", "output")
        )
    )
    emitted.update(item.rule_id for item in peer_signal_output_result.findings)
    peer_signal_input_result = _component_peer_pin_support.lint_report(
        _component_peer_pin_support.peer_signal_input_netlist()
    )
    emitted.update(item.rule_id for item in peer_signal_input_result.findings)
    peer_bidirectional_result = _component_peer_pin_support.lint_report(
        _component_peer_pin_support.peer_bidirectional_netlist()
    )
    emitted.update(item.rule_id for item in peer_bidirectional_result.findings)
    emitted.update(
        item.rule_id
        for item in candidates(_tests_design_lint_fixtures.generic_component_power_input_netlist())
    )
    emitted.update(
        item.rule_id
        for item in candidates(_tests_design_lint_fixtures.generic_component_power_output_netlist())
    )
    emitted.update(
        item.rule_id
        for item in candidates(
            _tests_test_usb_c_ports.usb_c_netlist(),
            usb_c_port_roster=UsbCPortRosterContext(state="not_configured"),
        )
    )
    emitted.update(usb_c_vbus_and_connector_return_review_rule_ids())
    emitted.update(
        item.rule_id for item in candidates(_tests_test_open_drain_heuristics.signal_netlist())
    )
    emitted.update(
        item.rule_id
        for item in candidates(
            _tests_test_open_drain_heuristics.signal_netlist(output_type="open_emitter")
        )
    )
    emitted.update(open_drain_voltage_rule_ids())
    emitted.update(
        item.rule_id
        for item in candidates(
            serial_participant_netlist(),
            serial_peer_roster=SerialPeerRosterContext(state="not_configured"),
        )
    )
    _, rs485_context, rs485_source = _rs485_peer_reference_support.rs485_peer_reference_fixture(
        reference_nets={"U1": "GND_A", "U2": "GND_B", "U3": "GND_A"}
    )
    rs485_scan = scan_rs485_peer_references(rs485_context, rs485_source)
    emitted.update(
        item.rule_id for item in candidates(rs485_source, rs485_peer_reference_scan=rs485_scan)
    )
    emitted.update(
        item.rule_id
        for item in candidates(_rs485_line_named_rail_fixtures.rs485_line_named_rail_netlist())
    )
    emitted.update(
        item.rule_id
        for item in candidates(_rs485_peer_assignment_fixtures.rs485_peer_assignment_netlist())
    )
    emitted.update(
        item.rule_id
        for item in candidates(_can_line_named_rail_fixtures.can_line_named_rail_netlist())
    )
    emitted.update(
        item.rule_id
        for item in candidates(_usb_c_cc_named_rail_fixtures.usb_c_cc_named_rail_netlist())
    )
    emitted.update(
        item.rule_id for item in candidates(_usb_c_cc_same_net_fixtures.usb_c_cc_same_net_netlist())
    )
    emitted.update(
        item.rule_id
        for item in candidates(
            _usb_c_superspeed_lane_fixtures.usb_c_superspeed_lane_netlist(swap_tx_lane_labels=True)
        )
    )
    emitted.update(
        item.rule_id
        for item in candidates(_usb_c_sbu_fixture_builder.usb_c_sbu_named_rail_netlist())
    )
    emitted.update(
        item.rule_id
        for item in candidates(
            _usb_c_sbu_fixture_builder.usb_c_sbu_named_rail_netlist(
                sbu1_net=None, sbu2_net="SBU2_BUS"
            )
        )
    )
    emitted.update(
        item.rule_id
        for item in candidates(_usb_c_sbu_same_net_fixtures.usb_c_sbu_same_net_netlist())
    )
    emitted.update(
        item.rule_id
        for item in candidates(
            _usb_c_sbu_same_net_fixture_builders.usb_c_cc_controller_same_net_netlist()
        )
    )
    emitted.update(
        item.rule_id
        for item in candidates(
            _usb_c_cc_endpoint_pairing_fixtures.usb_c_cc_endpoint_pairing_netlist()
        )
    )
    emitted.update(
        item.rule_id
        for item in candidates(_i3c_signal_named_rail_fixtures.i3c_signal_named_rail_netlist())
    )
    emitted.update(
        item.rule_id for item in candidates(_i3c_same_net_fixtures.i3c_same_net_netlist())
    )
    i3c_open_sda = _i3c_same_net_fixtures.i3c_same_net_netlist().model_copy(
        update={"nets": {"I3C_SCL": ("U1.2",)}}
    )
    emitted.update(item.rule_id for item in candidates(i3c_open_sda))
    emitted.update(
        item.rule_id
        for item in candidates(_gpio_control_voltage_fixtures.gpio_control_voltage_netlist())
    )
    emitted.update(
        item.rule_id
        for item in _tests_test_signal_divider_contract._report(fault="top-resistor-value").findings
    )
    return emitted
