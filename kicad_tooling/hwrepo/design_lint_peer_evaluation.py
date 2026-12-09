"""Collect source-bound peer evidence used by interface and connector heuristics."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

from .can_peer_reference_coverage import can_peer_reference_coverage
from .can_peer_reference_models import CanPeerReferenceCoverageReport
from .can_peer_reference_scan import CanPeerReferenceScan, scan_can_peer_references
from .component_peer_pin_evaluation import component_peer_pin_assignment_scans
from .component_peer_pin_scan import ComponentPeerPinAssignmentScans
from .connector_coverage_models import ConnectorCoverageReport
from .design_lint_finding_models import DesignLintRuleOverride
from .design_lint_rule_types import DesignLintRuleId
from .digital_peer_voltage_coverage import digital_peer_voltage_coverage
from .digital_peer_voltage_models import DigitalPeerVoltageRuleCoverage
from .digital_peer_voltage_scan import scan_digital_peer_voltage_reviews
from .digital_peer_voltage_types import DigitalPeerVoltageLintContext, DigitalPeerVoltageScan
from .i2c_peer_reference_coverage import i2c_peer_reference_coverage
from .i2c_peer_reference_models import I2cPeerReferenceCoverageReport
from .i2c_peer_reference_scan import I2cPeerReferenceScan, scan_i2c_peer_references
from .i3c_peer_reference_coverage import i3c_peer_reference_coverage
from .i3c_peer_reference_models import I3cPeerReferenceCoverageReport
from .i3c_peer_reference_scan import I3cPeerReferenceScan, scan_i3c_peer_references
from .models import Digest
from .netlist_contract_models import NetlistContract
from .rs485_peer_reference_scan import scan_rs485_peer_references
from .rs485_peer_reference_types import Rs485PeerReferenceContext, Rs485PeerReferenceScan
from .serial_participants import SerialPeerRosterContext
from .serial_peer_reference_coverage import serial_peer_reference_coverage
from .serial_peer_reference_models import SerialPeerReferenceCoverageReport
from .serial_peer_reference_scan import scan_serial_peer_reference_reviews
from .serial_peer_reference_types import SerialPeerReferenceScan
from .spi_peer_reference_scan import SpiPeerReferenceScan, scan_spi_peer_references
from .usb_data_path_models import UsbDataPathMap
from .usb_peer_reference_coverage import usb_peer_reference_coverage
from .usb_peer_reference_models import UsbPeerReferenceCoverageReport
from .usb_peer_reference_scan import scan_usb_peer_reference_reviews
from .usb_peer_reference_types import UsbPeerReferenceScan


@dataclass(frozen=True, slots=True)
class PeerDesignLintScanInputs:
    """Project-scoped contracts consumed by the peer evidence coordinator."""

    digital_peer_voltage_context: DigitalPeerVoltageLintContext | None = None
    serial_peer_roster: SerialPeerRosterContext | None = None
    rs485_peer_reference_context: Rs485PeerReferenceContext | None = None


@dataclass(frozen=True, slots=True)
class PeerDesignLintEvidence:
    """Source-bound peer scans and their current policy coverage summaries."""

    digital_peer_voltage_scan: DigitalPeerVoltageScan
    digital_peer_voltage_coverage: tuple[DigitalPeerVoltageRuleCoverage, ...]
    reviewed_connector_references: tuple[str, ...]
    peer_pin_assignment_scans: ComponentPeerPinAssignmentScans
    usb_peer_reference_scan: UsbPeerReferenceScan
    usb_peer_reference_coverage: UsbPeerReferenceCoverageReport | None
    serial_peer_reference_scan: SerialPeerReferenceScan
    serial_peer_reference_coverage: SerialPeerReferenceCoverageReport | None
    i2c_peer_reference_scan: I2cPeerReferenceScan
    i2c_peer_reference_coverage: I2cPeerReferenceCoverageReport | None
    i3c_peer_reference_scan: I3cPeerReferenceScan
    i3c_peer_reference_coverage: I3cPeerReferenceCoverageReport | None
    spi_peer_reference_scan: SpiPeerReferenceScan
    can_peer_reference_scan: CanPeerReferenceScan
    can_peer_reference_coverage: CanPeerReferenceCoverageReport | None
    rs485_peer_reference_scan: Rs485PeerReferenceScan


def scan_peer_design_lint_evidence(
    *,
    observed: NetlistContract,
    netlist_sha256: Digest | None,
    connector_coverage: ConnectorCoverageReport | None,
    inputs: PeerDesignLintScanInputs,
    usb_data_path_map: UsbDataPathMap | None,
    default_modes: Mapping[DesignLintRuleId, Literal["review", "block", "off"]],
    overrides: Mapping[str, DesignLintRuleOverride],
) -> PeerDesignLintEvidence:
    """Scan the peer interface families once and bind their applicability evidence."""
    peer_voltage_scope = inputs.digital_peer_voltage_context or DigitalPeerVoltageLintContext(
        state="not_configured"
    )
    digital_scan = scan_digital_peer_voltage_reviews(observed, peer_voltage_scope.analysis)
    digital_coverage = (
        ()
        if netlist_sha256 is None
        else digital_peer_voltage_coverage(
            digital_scan,
            peer_voltage_scope,
            default_modes,
            overrides,
            netlist_sha256,
        )
    )
    reviewed_references = (
        tuple(
            entry.reference
            for entry in connector_coverage.entries
            if entry.interface_id is not None
        )
        if connector_coverage is not None
        else ()
    )
    pin_scans = component_peer_pin_assignment_scans(observed, reviewed_references)
    usb_scan = scan_usb_peer_reference_reviews(
        observed,
        usb_data_path_map,
        reviewed_references,
    )
    usb_coverage = (
        None
        if netlist_sha256 is None
        else usb_peer_reference_coverage(
            usb_scan,
            default_modes,
            overrides,
            netlist_sha256,
            usb_data_path_map,
        )
    )
    serial_scope = inputs.serial_peer_roster or SerialPeerRosterContext(state="not_configured")
    serial_scan = scan_serial_peer_reference_reviews(
        observed,
        serial_scope.analysis,
        reviewed_references,
    )
    serial_coverage = (
        None
        if netlist_sha256 is None
        else serial_peer_reference_coverage(
            serial_scan,
            serial_scope,
            default_modes,
            overrides,
            netlist_sha256,
        )
    )
    i2c_scan = scan_i2c_peer_references(observed)
    i3c_scan = scan_i3c_peer_references(observed)
    spi_scan = scan_spi_peer_references(observed)
    can_scan = scan_can_peer_references(observed)
    rs485_scope = inputs.rs485_peer_reference_context or Rs485PeerReferenceContext(
        state="not_configured"
    )
    rs485_scan = scan_rs485_peer_references(rs485_scope, observed)
    i2c_coverage = (
        None
        if netlist_sha256 is None
        else i2c_peer_reference_coverage(
            i2c_scan,
            default_modes,
            overrides,
            netlist_sha256,
        )
    )
    i3c_coverage = (
        None
        if netlist_sha256 is None
        else i3c_peer_reference_coverage(
            i3c_scan,
            default_modes,
            overrides,
            netlist_sha256,
        )
    )
    can_coverage = (
        None
        if netlist_sha256 is None
        else can_peer_reference_coverage(
            can_scan,
            default_modes,
            overrides,
            netlist_sha256,
        )
    )
    return PeerDesignLintEvidence(
        digital_peer_voltage_scan=digital_scan,
        digital_peer_voltage_coverage=digital_coverage,
        reviewed_connector_references=reviewed_references,
        peer_pin_assignment_scans=pin_scans,
        usb_peer_reference_scan=usb_scan,
        usb_peer_reference_coverage=usb_coverage,
        serial_peer_reference_scan=serial_scan,
        serial_peer_reference_coverage=serial_coverage,
        i2c_peer_reference_scan=i2c_scan,
        i2c_peer_reference_coverage=i2c_coverage,
        i3c_peer_reference_scan=i3c_scan,
        i3c_peer_reference_coverage=i3c_coverage,
        spi_peer_reference_scan=spi_scan,
        can_peer_reference_scan=can_scan,
        can_peer_reference_coverage=can_coverage,
        rs485_peer_reference_scan=rs485_scan,
    )
