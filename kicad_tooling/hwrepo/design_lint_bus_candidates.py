"""Coordinate theme-specific bus and signal-pair candidate translators."""

from dataclasses import dataclass

from .design_lint_bus_inputs import BusCandidateInputs
from .design_lint_bus_named_rail_candidates import bus_named_rail_candidates
from .design_lint_can_candidates import scan_can_candidates
from .design_lint_debug_connector_candidates import debug_connector_pair_review_candidates
from .design_lint_ethernet_candidates import ethernet_candidates
from .design_lint_ethernet_inputs import EthernetCandidateInputs
from .design_lint_i2c_bus_candidates import scan_i2c_protocol_bus_candidates
from .design_lint_i2c_candidates import i2c_address_theme_candidates
from .design_lint_rs485_candidates import scan_rs485_candidates
from .design_lint_serial_bus_candidates import serial_protocol_bus_candidates
from .design_lint_signal_pair_candidates import (
    complementary_signal_candidates,
    named_differential_pair_candidates,
)
from .design_lint_spi_bus_candidates import scan_spi_protocol_bus_candidates
from .design_lint_two_wire_signal_candidates import two_wire_signal_candidates
from .design_lint_types import Candidate
from .design_lint_unconnected_interface_candidates import unconnected_interface_candidates
from .design_lint_usb_c_same_net_candidates import usb_c_same_net_candidates
from .design_lint_usb_netlist_candidates import (
    USB_NETLIST_RULE_IDS,
    UsbNetlistCandidateInputs,
    usb_netlist_candidates,
)
from .peer_reference_candidate_keys import (
    PeerReferenceCandidate,
    PeerReferenceCandidateKeys,
    validate_peer_reference_candidate_partition,
)
from .usb_c_cc_endpoint_pairing import crossed_usb_c_cc_endpoint_candidates
from .usb_c_sbu_same_net import usb_c_sbu_same_net_candidates
from .usb_c_superspeed_lane_labels import usb_c_superspeed_lane_label_mismatch_candidates


@dataclass(frozen=True, slots=True)
class BusCandidateResult:
    """Bus findings with the typed peer identities needed by coverage assembly."""

    candidates: tuple[Candidate, ...]
    peer_reference_candidates: tuple[PeerReferenceCandidate, ...]
    peer_reference_keys: PeerReferenceCandidateKeys

    def __post_init__(self) -> None:
        validate_peer_reference_candidate_partition(
            self.candidates,
            self.peer_reference_candidates,
        )
        expected = PeerReferenceCandidateKeys.from_candidates(self.peer_reference_candidates)
        if self.peer_reference_keys != expected:
            raise ValueError("Bus candidate peer keys must match typed candidate identities")


def bus_candidates(inputs: BusCandidateInputs) -> tuple[Candidate, ...]:
    """Coordinate bus and pair checks while preserving their stable output order."""
    return scan_bus_candidates(inputs).candidates


def scan_bus_candidates(inputs: BusCandidateInputs) -> BusCandidateResult:
    """Return bus findings with the typed peer subset used by coverage."""
    observed = inputs.observed
    component_peer_findings = inputs.component_peer_findings
    i2c_result = scan_i2c_protocol_bus_candidates(inputs)
    two_wire_candidates = two_wire_signal_candidates(
        observed,
        inputs.reviewed_connector_references,
        inputs.connector_coverage,
    )
    serial_candidates = serial_protocol_bus_candidates(inputs)
    debug_connector_candidates = debug_connector_pair_review_candidates(
        observed,
        inputs.reviewed_connector_references,
        inputs.connector_coverage,
    )
    spi_result = scan_spi_protocol_bus_candidates(inputs)
    unconnected_interface_candidates_result = unconnected_interface_candidates(
        observed,
        netlist_sha256=inputs.netlist_sha256,
        include_usb_data=False,
    )
    can_result = scan_can_candidates(
        observed,
        inputs.can_peer_reference_scan,
        component_peer_findings,
        inputs.reviewed_connector_references,
        inputs.connector_coverage,
    )
    rs485_result = scan_rs485_candidates(
        observed,
        inputs.rs485_peer_reference_scan,
        component_peer_findings,
        inputs.reviewed_connector_references,
        inputs.connector_coverage,
    )
    ethernet_candidate_items = ethernet_candidates(
        EthernetCandidateInputs(
            observed=inputs.observed,
            reviewed_connector_references=inputs.reviewed_connector_references,
            connector_coverage=inputs.connector_coverage,
        )
    )
    named_rail_candidates = bus_named_rail_candidates(observed)
    complementary_candidates = complementary_signal_candidates(
        observed,
        inputs.complementary_alias_resolution,
        netlist_sha256=inputs.netlist_sha256,
    )
    usb_lane_candidates = usb_c_superspeed_lane_label_mismatch_candidates(
        observed,
        netlist_sha256=inputs.netlist_sha256,
    )
    usb_data_candidates = usb_netlist_candidates(
        UsbNetlistCandidateInputs(
            observed=observed,
            netlist_sha256=inputs.netlist_sha256,
        )
    )
    usb_c_same_net_candidates_result = usb_c_same_net_candidates(
        observed,
        inputs.reviewed_connector_references,
    )
    crossed_cc_candidates = crossed_usb_c_cc_endpoint_candidates(
        observed,
        netlist_sha256=inputs.netlist_sha256,
    )
    sbu_candidates = usb_c_sbu_same_net_candidates(
        observed,
        netlist_sha256=inputs.netlist_sha256,
    )
    differential_pair_candidates = named_differential_pair_candidates(
        observed,
        inputs.pcb_differential_pair_rule_map,
    )
    i2c_address_candidates = i2c_address_theme_candidates(inputs.i2c_address)
    candidates = (
        *i2c_result.candidates,
        *two_wire_candidates,
        *serial_candidates,
        *debug_connector_candidates,
        *spi_result.candidates,
        *(
            candidate
            for candidate in unconnected_interface_candidates_result
            if candidate.rule_id not in USB_NETLIST_RULE_IDS
        ),
        *can_result.candidates,
        *rs485_result.candidates,
        *ethernet_candidate_items,
        *named_rail_candidates,
        *complementary_candidates,
        *usb_lane_candidates,
        *usb_data_candidates,
        *usb_c_same_net_candidates_result,
        *crossed_cc_candidates,
        *sbu_candidates,
        *differential_pair_candidates,
        *i2c_address_candidates,
    )
    peer_candidates = (
        *i2c_result.peer_reference_candidates,
        *spi_result.peer_reference_candidates,
        *can_result.peer_reference_candidates,
        *rs485_result.peer_reference_candidates,
    )
    return BusCandidateResult(
        candidates=candidates,
        peer_reference_candidates=peer_candidates,
        peer_reference_keys=PeerReferenceCandidateKeys.from_candidates(peer_candidates),
    )
