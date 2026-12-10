"""Coordinate peer candidates from one prepared, source-bound scan request."""

from __future__ import annotations

from .design_lint_digital_peer_voltage_candidates import digital_peer_voltage_candidates
from .design_lint_peer_inputs import PeerCandidateScanInputs
from .design_lint_serial_peer_candidates import (
    serial_reference_candidates,
    serial_unmapped_peer_candidates,
)
from .design_lint_spi_peer_candidates import spi_participant_candidates
from .design_lint_types import Candidate
from .design_lint_usb_peer_group_candidates import (
    usb_c_peer_candidates,
    usb_peer_group_candidates,
)
from .digital_peer_voltage_scan import scan_digital_peer_voltage_reviews
from .digital_peer_voltage_types import DigitalPeerVoltageLintContext
from .power_gpio_control_voltage import gpio_to_control_input_voltage_candidates
from .serial_participants import SerialPeerRosterContext
from .serial_peer_reference_scan import scan_serial_peer_reference_reviews
from .spi_participants import SpiRosterContext
from .usb_c_ports import UsbCPortRosterContext
from .usb_peer_reference_scan import scan_usb_peer_reference_reviews


def scan_peer_candidates(inputs: PeerCandidateScanInputs) -> tuple[Candidate, ...]:
    """Coordinate peer scans from one typed, prepared peer request."""
    observed = inputs.observed
    peer_inputs = inputs.peer
    reviewed_connector_references = inputs.reviewed_connector_references
    spi_roster = inputs.spi_roster
    usb_data_path = inputs.usb_data_path
    usb_data_path_map = usb_data_path.authored_map
    serial_scope = peer_inputs.serial_roster or SerialPeerRosterContext(state="not_configured")
    serial_reference_scan = peer_inputs.serial_reference_scan or scan_serial_peer_reference_reviews(
        observed,
        serial_scope.analysis,
        reviewed_connector_references,
    )
    usb_scan = peer_inputs.usb_reference_scan or scan_usb_peer_reference_reviews(
        observed,
        usb_data_path_map,
        reviewed_connector_references,
    )
    spi_scope = spi_roster or SpiRosterContext(state="not_configured")
    peer_voltage_scope = peer_inputs.digital_voltage_context or DigitalPeerVoltageLintContext(
        state="not_configured"
    )
    peer_voltage_scan = peer_inputs.digital_voltage_scan or scan_digital_peer_voltage_reviews(
        observed,
        peer_voltage_scope.analysis,
    )
    usb_c_scope = peer_inputs.usb_c_port_roster or UsbCPortRosterContext(state="not_configured")
    return (
        *serial_unmapped_peer_candidates(observed, serial_scope),
        *serial_reference_candidates(serial_reference_scan, serial_scope),
        *usb_peer_group_candidates(
            observed,
            usb_scan,
            usb_data_path,
            reviewed_connector_references,
            netlist_sha256=inputs.netlist_sha256,
        ),
        *spi_participant_candidates(observed, spi_scope),
        *digital_peer_voltage_candidates(peer_voltage_scope, peer_voltage_scan),
        *gpio_to_control_input_voltage_candidates(
            observed,
            peer_voltage_scope.analysis,
            netlist_sha256=inputs.netlist_sha256,
            voltage_context=peer_voltage_scope,
        ),
        *usb_c_peer_candidates(observed, usb_c_scope, reviewed_connector_references),
    )
