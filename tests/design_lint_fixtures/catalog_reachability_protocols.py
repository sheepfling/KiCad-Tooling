"""Protocol-specific synthetic cases for catalog reachability coverage."""

from __future__ import annotations

from kicad_tooling.hwrepo.bus_ethernet_signal_named_rail import (
    ethernet_signal_on_named_rail_candidates,
)
from kicad_tooling.hwrepo.design_lint import candidates
from kicad_tooling.hwrepo.rs485_peer_reference_scan import scan_rs485_peer_references
from kicad_tooling.hwrepo.serial_participants import SerialPeerRosterContext
from kicad_tooling.hwrepo.spi_participants import SpiRosterContext
from kicad_tooling.hwrepo.usb_c_ports import UsbCPortRosterContext
from tests.design_lint_fixtures.buses import spi_active_low_select_netlist
from tests.design_lint_fixtures.can_line_named_rail import can_line_named_rail_netlist
from tests.design_lint_fixtures.can_signal_named_rail import (
    can_connector_signal_on_named_rail_netlist,
)
from tests.design_lint_fixtures.catalog_reachability import (
    usb_c_vbus_and_connector_return_review_rule_ids,
)
from tests.design_lint_fixtures.catalog_reachability_ethernet_management_same_net import (
    ethernet_management_same_net_rule_ids,
)
from tests.design_lint_fixtures.ethernet_signal_named_rail import (
    ethernet_signal_on_named_rail_netlist,
)
from tests.design_lint_fixtures.gpio_control_voltage import gpio_control_voltage_netlist
from tests.design_lint_fixtures.i2c_sda_scl_resistive_bridge import (
    i2c_sda_scl_resistive_bridge_netlist,
)
from tests.design_lint_fixtures.i2c_signal_named_rail import (
    i2c_connector_signal_on_named_rail_netlist,
)
from tests.design_lint_fixtures.i2s_signal_named_rail import i2s_signal_named_rail_netlist
from tests.design_lint_fixtures.i3c_same_net import i3c_same_net_netlist
from tests.design_lint_fixtures.i3c_signal_named_rail import i3c_signal_named_rail_netlist
from tests.design_lint_fixtures.jtag_clock_mode_same_net import (
    jtag_clock_mode_same_net_netlist,
)
from tests.design_lint_fixtures.jtag_data_same_net import jtag_data_same_net_netlist
from tests.design_lint_fixtures.jtag_signal_named_rail import jtag_signal_named_rail_netlist
from tests.design_lint_fixtures.jtag_tdo_output_sharing import jtag_tdo_output_sharing_netlist
from tests.design_lint_fixtures.open_drain_control_voltage import open_drain_control_voltage_netlist
from tests.design_lint_fixtures.rs485_line_named_rail import rs485_line_named_rail_netlist
from tests.design_lint_fixtures.rs485_receiver_output_sharing import (
    rs485_receiver_output_sharing_netlist,
)
from tests.design_lint_fixtures.spi_signal_named_rail import (
    spi_connector_signal_on_named_rail_netlist,
)
from tests.design_lint_fixtures.swd_signal_named_rail import swd_signal_named_rail_netlist
from tests.design_lint_fixtures.usb_c_cc_endpoint_pairing import usb_c_cc_endpoint_pairing_netlist
from tests.design_lint_fixtures.usb_c_cc_named_rail import usb_c_cc_named_rail_netlist
from tests.design_lint_fixtures.usb_c_cc_same_net import usb_c_cc_same_net_netlist
from tests.design_lint_fixtures.usb_c_sbu_named_rail import usb_c_sbu_named_rail_netlist
from tests.design_lint_fixtures.usb_c_sbu_same_net import (
    usb_c_cc_controller_same_net_netlist,
    usb_c_sbu_same_net_netlist,
)
from tests.design_lint_fixtures.usb_c_superspeed_lanes import usb_c_superspeed_lane_netlist
from tests.design_lint_fixtures.usb_data_pair_resistive_bridge import (
    usb_data_pair_bridge_netlist,
)
from tests.design_lint_fixtures.usb_signal_named_rail import usb_signal_on_named_rail_netlist
from tests.rs485_peer_reference_support import rs485_peer_reference_fixture
from tests.serial_participant_support import serial_netlist
from tests.test_open_drain_heuristics import signal_netlist
from tests.test_signal_divider_contract import _report as signal_divider_report
from tests.test_usb_c_ports import usb_c_netlist


def protocol_rule_ids() -> set[str]:
    """Return rules emitted by focused serial, USB, I3C, and control cases."""
    emitted = {
        item.rule_id
        for item in candidates(
            usb_c_netlist(),
            usb_c_port_roster=UsbCPortRosterContext(state="not_configured"),
        )
    }
    emitted.update(ethernet_management_same_net_rule_ids())
    emitted.update(item.rule_id for item in candidates(signal_netlist()))
    emitted.update(item.rule_id for item in candidates(signal_netlist(output_type="open_emitter")))
    emitted.update(
        item.rule_id
        for item in candidates(
            serial_netlist(), serial_peer_roster=SerialPeerRosterContext(state="not_configured")
        )
    )
    _, rs485_context, rs485_source = rs485_peer_reference_fixture(
        reference_nets={"U1": "GND_A", "U2": "GND_B", "U3": "GND_A"}
    )
    rs485_scan = scan_rs485_peer_references(rs485_context, rs485_source)
    emitted.update(
        item.rule_id for item in candidates(rs485_source, rs485_peer_reference_scan=rs485_scan)
    )
    emitted.update(item.rule_id for item in candidates(rs485_line_named_rail_netlist()))
    emitted.update(item.rule_id for item in candidates(rs485_line_named_rail_netlist(pin="J1.1")))
    emitted.update(item.rule_id for item in candidates(rs485_receiver_output_sharing_netlist()))
    emitted.update(
        item.rule_id for item in candidates(usb_signal_on_named_rail_netlist(pin="J1.1"))
    )
    emitted.update(
        item.rule_id
        for item in ethernet_signal_on_named_rail_candidates(
            ethernet_signal_on_named_rail_netlist(pin="J1.1")
        )
    )
    emitted.update(item.rule_id for item in candidates(can_line_named_rail_netlist()))
    emitted.update(item.rule_id for item in candidates(can_line_named_rail_netlist(reference="J1")))
    emitted.update(
        item.rule_id for item in candidates(can_connector_signal_on_named_rail_netlist())
    )
    emitted.update(item.rule_id for item in candidates(usb_c_cc_named_rail_netlist()))
    emitted.update(item.rule_id for item in candidates(usb_c_cc_named_rail_netlist(reference="J1")))
    emitted.update(usb_c_vbus_and_connector_return_review_rule_ids())
    emitted.update(item.rule_id for item in candidates(usb_c_cc_same_net_netlist()))
    emitted.update(
        item.rule_id for item in candidates(usb_c_superspeed_lane_netlist(swap_tx_lane_labels=True))
    )
    emitted.update(item.rule_id for item in candidates(usb_c_sbu_named_rail_netlist()))
    emitted.update(
        item.rule_id
        for item in candidates(usb_c_sbu_named_rail_netlist(sbu1_net=None, sbu2_net="SBU2_BUS"))
    )
    emitted.update(item.rule_id for item in candidates(usb_c_sbu_same_net_netlist()))
    emitted.update(item.rule_id for item in candidates(usb_c_cc_controller_same_net_netlist()))
    emitted.update(item.rule_id for item in candidates(usb_c_cc_endpoint_pairing_netlist()))
    emitted.update(item.rule_id for item in candidates(usb_data_pair_bridge_netlist()))
    emitted.update(item.rule_id for item in candidates(i2c_sda_scl_resistive_bridge_netlist()))
    emitted.update(item.rule_id for item in candidates(i3c_signal_named_rail_netlist()))
    emitted.update(
        item.rule_id for item in candidates(i3c_signal_named_rail_netlist(reference="J1"))
    )
    emitted.update(
        item.rule_id for item in candidates(i2c_connector_signal_on_named_rail_netlist())
    )
    emitted.update(
        item.rule_id for item in candidates(spi_connector_signal_on_named_rail_netlist())
    )
    emitted.update(
        item.rule_id
        for item in candidates(
            spi_active_low_select_netlist(resistor_values=("10k",)),
            spi_roster=SpiRosterContext(state="not_configured"),
            netlist_sha256="c" * 64,
        )
    )
    emitted.update(
        item.rule_id for item in candidates(i2s_signal_named_rail_netlist(rail_pins={"1": "GND"}))
    )
    emitted.update(
        item.rule_id for item in candidates(jtag_signal_named_rail_netlist(rail_pins={"1": "GND"}))
    )
    emitted.update(item.rule_id for item in candidates(jtag_tdo_output_sharing_netlist()))
    emitted.update(item.rule_id for item in candidates(jtag_data_same_net_netlist()))
    emitted.update(item.rule_id for item in candidates(jtag_clock_mode_same_net_netlist()))
    emitted.update(
        item.rule_id
        for item in candidates(
            swd_signal_named_rail_netlist(rail_pins={"1": "GND", "3": "+3V3", "4": "+5V"})
        )
    )
    i3c_source = i3c_same_net_netlist()
    emitted.update(item.rule_id for item in candidates(i3c_source))
    i3c_open_sda = i3c_source.model_copy(update={"nets": {"I3C_SCL": ("U1.2",)}})
    emitted.update(item.rule_id for item in candidates(i3c_open_sda))
    emitted.update(item.rule_id for item in candidates(gpio_control_voltage_netlist()))
    emitted.update(item.rule_id for item in candidates(open_drain_control_voltage_netlist()))
    emitted.update(
        item.rule_id for item in signal_divider_report(fault="top-resistor-value").findings
    )
    return emitted
