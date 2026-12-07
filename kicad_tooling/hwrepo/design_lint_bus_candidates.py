"""Coordinate theme-specific bus and signal-pair candidate translators."""

from dataclasses import dataclass

from .bus_ethernet_management_same_net import ethernet_management_same_net_candidates
from .bus_ethernet_pair_labels import (
    ethernet_data_label_mismatch_candidates,
    ethernet_management_label_mismatch_candidates,
)
from .design_lint_bus_inputs import BusCandidateInputs
from .design_lint_bus_named_rail_candidates import bus_named_rail_candidates
from .design_lint_can_candidates import can_candidates
from .design_lint_ethernet_generic_connector_candidates import (
    ethernet_generic_connector_pair_review_candidates,
)
from .design_lint_ethernet_management_generic_connector_candidates import (
    ethernet_management_generic_connector_pair_review_candidates,
)
from .design_lint_ethernet_unconnected_candidates import ethernet_unconnected_pin_candidates
from .design_lint_i2c_bus_candidates import i2c_protocol_bus_candidates
from .design_lint_i2c_candidates import i2c_address_theme_candidates
from .design_lint_i3c_bus_candidates import i3c_protocol_bus_candidates
from .design_lint_interfaces_usb_data_polarity import usb_data_polarity_label_candidates
from .design_lint_jtag_generic_connector_candidates import (
    jtag_generic_connector_pair_review_candidates,
)
from .design_lint_rs485_candidates import rs485_candidates
from .design_lint_serial_bus_candidates import serial_protocol_bus_candidates
from .design_lint_signal_pair_candidates import (
    complementary_signal_candidates,
    named_differential_pair_candidates,
)
from .design_lint_spi_bus_candidates import spi_protocol_bus_candidates
from .design_lint_swd_generic_connector_candidates import (
    swd_generic_connector_pair_review_candidates,
)
from .design_lint_two_wire_signal_candidates import two_wire_signal_candidates
from .design_lint_types import Candidate
from .design_lint_unconnected_interface_candidates import unconnected_interface_candidates
from .design_lint_usb_c_same_net_candidates import usb_c_same_net_candidates
from .ethernet_col_output_sharing import ethernet_mii_collision_output_sharing_candidates
from .ethernet_crs_dv_output_sharing import ethernet_crs_dv_output_sharing_candidates
from .ethernet_crs_output_sharing import ethernet_crs_output_sharing_candidates
from .ethernet_rx_clock_output_sharing import ethernet_rx_clock_output_sharing_candidates
from .ethernet_rx_output_sharing import ethernet_rx_output_sharing_candidates
from .ethernet_rx_status_output_sharing import ethernet_rx_status_output_sharing_candidates
from .ethernet_tx_clock_output_sharing import ethernet_tx_clock_output_sharing_candidates
from .i2s_clock_data_same_net import i2s_clock_data_same_net_candidates
from .i2s_data_output_sharing import i2s_data_output_sharing_candidates
from .i2s_same_net import i2s_clock_frame_same_net_candidates
from .jtag_clock_mode_same_net import jtag_tck_tms_same_net_candidates
from .jtag_data_same_net import jtag_tdi_tdo_same_net_candidates
from .jtag_tdo_output_sharing import jtag_tdo_outputs_share_net_candidates
from .peer_reference_candidate_keys import PeerReferenceCandidateKeys
from .swd_same_net import swdio_swclk_same_net_candidates
from .usb_c_cc_endpoint_pairing import crossed_usb_c_cc_endpoint_candidates
from .usb_c_sbu_same_net import usb_c_sbu_same_net_candidates
from .usb_c_superspeed_lane_labels import usb_c_superspeed_lane_label_mismatch_candidates
from .usb_data_pair_resistive_bridge import usb_data_pair_resistive_bridge_candidates
from .usb_data_same_net import usb_data_same_net_candidates


@dataclass(frozen=True, slots=True)
class BusCandidateResult:
    """Bus findings with the typed peer identities needed by coverage assembly."""

    candidates: tuple[Candidate, ...]
    peer_reference_keys: PeerReferenceCandidateKeys

    def __post_init__(self) -> None:
        expected = PeerReferenceCandidateKeys.from_candidates(self.candidates)
        if self.peer_reference_keys != expected:
            raise ValueError("Bus candidate peer keys must match typed candidate identities")


def bus_candidates(inputs: BusCandidateInputs) -> tuple[Candidate, ...]:
    """Coordinate bus and pair checks while preserving their stable output order."""
    observed = inputs.observed
    component_peer_findings = inputs.component_peer_findings
    return (
        *i2c_protocol_bus_candidates(inputs),
        *i3c_protocol_bus_candidates(inputs),
        *i2s_clock_data_same_net_candidates(observed),
        *i2s_data_output_sharing_candidates(observed),
        *i2s_clock_frame_same_net_candidates(observed),
        *two_wire_signal_candidates(
            observed,
            inputs.schematic_power_symbols,
            netlist_sha256=inputs.netlist_sha256,
        ),
        *serial_protocol_bus_candidates(inputs),
        *spi_protocol_bus_candidates(inputs),
        *unconnected_interface_candidates(observed),
        *can_candidates(
            observed,
            inputs.can_peer_reference_scan,
            component_peer_findings,
            inputs.reviewed_connector_references,
            inputs.connector_coverage,
            inputs.can_termination_coverage,
            schematic_power_symbols=inputs.schematic_power_symbols,
            netlist_sha256=inputs.netlist_sha256,
        ),
        *rs485_candidates(
            observed,
            inputs.rs485_peer_reference_scan,
            component_peer_findings,
            inputs.reviewed_connector_references,
            inputs.connector_coverage,
        ),
        *ethernet_data_label_mismatch_candidates(observed),
        *ethernet_management_label_mismatch_candidates(observed),
        *ethernet_management_same_net_candidates(observed),
        *ethernet_crs_dv_output_sharing_candidates(observed),
        *ethernet_crs_output_sharing_candidates(observed),
        *ethernet_rx_output_sharing_candidates(observed),
        *ethernet_rx_clock_output_sharing_candidates(observed),
        *ethernet_rx_status_output_sharing_candidates(observed),
        *ethernet_tx_clock_output_sharing_candidates(observed),
        *ethernet_mii_collision_output_sharing_candidates(observed),
        *ethernet_unconnected_pin_candidates(observed),
        *ethernet_generic_connector_pair_review_candidates(
            observed,
            inputs.reviewed_connector_references,
            inputs.connector_coverage,
        ),
        *ethernet_management_generic_connector_pair_review_candidates(
            observed,
            inputs.reviewed_connector_references,
            inputs.connector_coverage,
        ),
        *swd_generic_connector_pair_review_candidates(
            observed,
            inputs.reviewed_connector_references,
            inputs.connector_coverage,
        ),
        *swdio_swclk_same_net_candidates(observed),
        *jtag_generic_connector_pair_review_candidates(
            observed,
            inputs.reviewed_connector_references,
            inputs.connector_coverage,
        ),
        *jtag_tdo_outputs_share_net_candidates(observed),
        *jtag_tdi_tdo_same_net_candidates(observed),
        *jtag_tck_tms_same_net_candidates(observed),
        *bus_named_rail_candidates(
            observed,
            inputs.schematic_power_symbols,
            inputs.netlist_sha256,
        ),
        *complementary_signal_candidates(observed, inputs.complementary_alias_resolution),
        *usb_data_polarity_label_candidates(observed),
        *usb_c_superspeed_lane_label_mismatch_candidates(observed),
        *usb_data_same_net_candidates(observed),
        *usb_data_pair_resistive_bridge_candidates(observed),
        *usb_c_same_net_candidates(observed, inputs.reviewed_connector_references),
        *crossed_usb_c_cc_endpoint_candidates(observed),
        *usb_c_sbu_same_net_candidates(observed),
        *named_differential_pair_candidates(observed, inputs.pcb_differential_pair_rule_map),
        *i2c_address_theme_candidates(inputs.i2c_address),
    )


def scan_bus_candidates(inputs: BusCandidateInputs) -> BusCandidateResult:
    """Return bus findings and their source-derived peer coverage identities."""
    found = bus_candidates(inputs)
    return BusCandidateResult(
        candidates=found,
        peer_reference_keys=PeerReferenceCandidateKeys.from_candidates(found),
    )
