"""Collect source-bound peer evidence used by interface and connector heuristics."""

from __future__ import annotations

from dataclasses import dataclass

from .can_peer_reference_coverage import can_peer_reference_coverage
from .can_peer_reference_models import CanPeerReferenceCoverageReport
from .can_peer_reference_scan import CanPeerReferenceScan, scan_can_peer_references
from .component_peer_pin_evaluation import component_peer_pin_assignment_scans
from .component_peer_pin_scan import ComponentPeerPinAssignmentScans
from .connector_coverage_models import ConnectorCoverageReport
from .design_lint_rule_mode_index import DesignLintRuleModeIndex
from .digital_peer_voltage_coverage import digital_peer_voltage_coverage
from .digital_peer_voltage_models import DigitalPeerVoltageRuleCoverage
from .digital_peer_voltage_scan import scan_digital_peer_voltage_reviews
from .digital_peer_voltage_types import DigitalPeerVoltageLintContext, DigitalPeerVoltageScan
from .i2c_peer_reference_coverage import i2c_peer_reference_coverage
from .i2c_peer_reference_models import I2cPeerReferenceCoverageReport
from .i2c_peer_reference_scan import I2cPeerReferenceScan, scan_i2c_peer_references
from .model_primitives import Digest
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

    netlist_sha256: Digest | None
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
    spi_peer_reference_scan: SpiPeerReferenceScan
    can_peer_reference_scan: CanPeerReferenceScan
    can_peer_reference_coverage: CanPeerReferenceCoverageReport | None
    rs485_peer_reference_scan: Rs485PeerReferenceScan

    def require_current_source(
        self,
        *,
        observed: NetlistContract,
        netlist_sha256: Digest | None,
        connector_coverage: ConnectorCoverageReport | None,
        inputs: PeerDesignLintScanInputs,
        usb_data_path_map: UsbDataPathMap | None,
        rule_modes: DesignLintRuleModeIndex,
    ) -> None:
        """Require scans and coverage to match the admitted netlist and policy."""
        if self.netlist_sha256 != netlist_sha256:
            raise ValueError("Peer evidence must match the request's netlist source")

        current = scan_peer_design_lint_evidence(
            observed=observed,
            netlist_sha256=netlist_sha256,
            connector_coverage=connector_coverage,
            inputs=inputs,
            usb_data_path_map=usb_data_path_map,
            rule_modes=rule_modes,
        )
        if self.digital_peer_voltage_coverage != current.digital_peer_voltage_coverage:
            raise ValueError("Digital peer coverage must match the admitted scan")
        if self.usb_peer_reference_coverage != current.usb_peer_reference_coverage:
            raise ValueError("USB peer coverage must match the admitted scan")
        if self.serial_peer_reference_coverage != current.serial_peer_reference_coverage:
            raise ValueError("Serial peer coverage must match the admitted scan")
        if self.i2c_peer_reference_coverage != current.i2c_peer_reference_coverage:
            raise ValueError("I2C peer coverage must match the admitted scan")
        if self.can_peer_reference_coverage != current.can_peer_reference_coverage:
            raise ValueError("CAN peer coverage must match the admitted scan")
        if self != current:
            raise ValueError("Prepared peer scans must match the admitted netlist and contexts")


def scan_peer_design_lint_evidence(
    *,
    observed: NetlistContract,
    netlist_sha256: Digest | None,
    connector_coverage: ConnectorCoverageReport | None,
    inputs: PeerDesignLintScanInputs,
    usb_data_path_map: UsbDataPathMap | None,
    rule_modes: DesignLintRuleModeIndex,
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
            rule_modes,
            netlist_sha256,
        )
    )
    reviewed_references = (
        connector_coverage.reviewed_connector_references if connector_coverage is not None else ()
    )
    pin_scans = component_peer_pin_assignment_scans(
        observed,
        reviewed_references,
        netlist_sha256=netlist_sha256,
    )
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
            rule_modes,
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
            rule_modes,
            netlist_sha256,
        )
    )
    i2c_scan = scan_i2c_peer_references(observed)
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
            rule_modes,
            netlist_sha256,
        )
    )
    can_coverage = (
        None
        if netlist_sha256 is None
        else can_peer_reference_coverage(
            can_scan,
            rule_modes,
            netlist_sha256,
        )
    )
    return PeerDesignLintEvidence(
        netlist_sha256=netlist_sha256,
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
        spi_peer_reference_scan=spi_scan,
        can_peer_reference_scan=can_scan,
        can_peer_reference_coverage=can_coverage,
        rs485_peer_reference_scan=rs485_scan,
    )
