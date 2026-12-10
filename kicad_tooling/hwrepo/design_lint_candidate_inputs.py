"""Required capability groups passed to the shared design-lint scanner."""

from __future__ import annotations

from dataclasses import dataclass

from .component_peer_pin_scan import ComponentPeerPinAssignmentScans
from .crystal_network_models import CrystalNetworkCoverageReport
from .design_lint_bus_inputs import BusCandidateInputs
from .design_lint_connector_inputs import (
    ConnectorCandidateInputs,
    ConnectorCandidateScanInputs,
)
from .design_lint_connector_no_connect_evidence import (
    source_bound_schematic_no_connect_markers,
)
from .design_lint_control_inputs import ControlCandidateInputs
from .design_lint_pcb_inputs import PcbCandidateInputs
from .design_lint_peer_inputs import PeerCandidateInputs
from .design_lint_power_inputs import PowerCandidateInputs
from .design_lint_report_status_evidence import DesignLintResolvedCoverage
from .design_lint_rule_models import DesignLintRuleCatalog
from .design_lint_usb_data_path_inputs import UsbDataPathCandidateInputs
from .electrical_contract_source_binding import ElectricalContractSourceIdentity
from .external_protection_models import ExternalProtectionCoverageReport
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract
from .rc_filter_models import RcFilterCoverageReport
from .regulator_feedback_models import RegulatorFeedbackCoverageReport
from .schematic_geometry import SchematicGeometryScan
from .signal_divider_models import SignalDividerCoverageReport
from .stm32_pin_map_models import Stm32PinMapCoverageReport


@dataclass(frozen=True, slots=True)
class ComponentCandidateInputs:
    """Component requirements and shared pin-assignment evidence."""

    peer_pin_assignment_scans: ComponentPeerPinAssignmentScans | None
    peer_power_output_review_enabled: bool

    def require_peer_power_output_mode(self, *, enabled: bool) -> None:
        """Require this review switch to match the admitted rule mode."""
        if self.peer_power_output_review_enabled != enabled:
            raise ValueError("Prepared component candidates must match the admitted rule mode")


@dataclass(frozen=True, slots=True)
class MappedCandidateInputs:
    """Source-bound schematic and mapped electrical requirement reports."""

    external_protection: ExternalProtectionCoverageReport | None
    crystal_network: CrystalNetworkCoverageReport | None
    regulator_feedback: RegulatorFeedbackCoverageReport | None
    signal_divider: SignalDividerCoverageReport | None
    rc_filter: RcFilterCoverageReport | None
    netlist_sha256: Digest | None = None

    def __post_init__(self) -> None:
        reports = (
            self.external_protection,
            self.crystal_network,
            self.regulator_feedback,
            self.signal_divider,
            self.rc_filter,
        )
        if any(
            report is not None
            and self.netlist_sha256 is not None
            and report.netlist_sha256 is not None
            and report.netlist_sha256 != self.netlist_sha256
            and report.status != "BLOCKED"
            for report in reports
        ):
            raise ValueError("Actionable mapped coverage must match its netlist source")

    def require_resolved_coverage(self, coverage: DesignLintResolvedCoverage) -> None:
        """Keep mapped candidates on the normalized reports admitted for evaluation."""
        actual = (
            self.external_protection,
            self.crystal_network,
            self.regulator_feedback,
            self.signal_divider,
            self.rc_filter,
        )
        expected = (
            coverage.external_protection,
            coverage.crystal_network,
            coverage.regulator_feedback,
            coverage.signal_divider,
            coverage.rc_filter,
        )
        if actual != expected:
            raise ValueError("Mapped candidates must use resolved coverage reports")


@dataclass(frozen=True, slots=True)
class DesignLintCandidateInputs:
    """All required theme groups for shared legacy and prepared scans."""

    observed: NetlistContract
    catalog: DesignLintRuleCatalog
    schematic_geometry: SchematicGeometryScan | None
    stm32_pin_map_coverage: Stm32PinMapCoverageReport | None
    reviewed_connector_references: tuple[str, ...]
    connector: ConnectorCandidateInputs
    component: ComponentCandidateInputs
    control: ControlCandidateInputs
    power: PowerCandidateInputs
    bus: BusCandidateInputs
    peer: PeerCandidateInputs
    mapped: MappedCandidateInputs
    pcb: PcbCandidateInputs
    usb_data_path: UsbDataPathCandidateInputs
    netlist_sha256: Digest | None = None
    electrical_contract_source_identity: ElectricalContractSourceIdentity | None = None

    def __post_init__(self) -> None:
        if self.bus.observed is not self.observed and self.bus.observed != self.observed:
            raise ValueError("Candidate inputs must share one observed native netlist")
        ConnectorCandidateScanInputs(
            observed=self.observed,
            connector=self.connector,
            reviewed_connector_references=self.reviewed_connector_references,
            netlist_sha256=self.netlist_sha256,
        )
        if self.bus.netlist_sha256 != self.netlist_sha256:
            raise ValueError("Candidate inputs must share one netlist source digest")
        if self.control.observed is not self.observed and self.control.observed != self.observed:
            raise ValueError("Candidate inputs must share one observed native netlist")
        if self.control.netlist_sha256 != self.netlist_sha256:
            raise ValueError("Candidate inputs must share one control netlist source digest")
        if (
            self.control.electrical_contract_source_identity
            != self.electrical_contract_source_identity
        ):
            raise ValueError(
                "Control candidates must share the current electrical-contract identity"
            )
        if (
            self.bus.i2c_pullup.electrical_contract_source_identity
            != self.electrical_contract_source_identity
        ):
            raise ValueError("I2C candidates must share the current electrical-contract identity")
        if self.mapped.netlist_sha256 != self.netlist_sha256:
            raise ValueError("Mapped candidate inputs must match the candidate netlist source")
        if (
            self.component.peer_pin_assignment_scans is not None
            and self.component.peer_pin_assignment_scans.netlist_sha256 != self.netlist_sha256
        ):
            raise ValueError("Component peer-pin scans must match the candidate netlist source")
        if self.peer.netlist_sha256 != self.netlist_sha256:
            raise ValueError("Peer candidate scans must match the candidate netlist source")
        if (
            self.stm32_pin_map_coverage is not None
            and self.stm32_pin_map_coverage.status in {"COMPLETE", "INCOMPLETE"}
            and self.stm32_pin_map_coverage.netlist_sha256 != self.netlist_sha256
        ):
            raise ValueError("STM32 pin-map coverage must match the candidate netlist source")
        if self.bus.reviewed_connector_references != self.reviewed_connector_references:
            raise ValueError("Candidate inputs must share reviewed connector references")
        if self.bus.component_peer_findings:
            raise ValueError("Component peer findings are computed by the candidate scanner")

    def require_resolved_coverage(
        self,
        coverage: DesignLintResolvedCoverage,
        *,
        request_schematic_geometry: SchematicGeometryScan | None,
    ) -> None:
        """Bind normalized coverage and geometry inputs to their admitted sources."""
        self.control.require_resolved_coverage(coverage.control_input_bias)
        self.mapped.require_resolved_coverage(coverage)
        self.bus.require_resolved_coverage(
            i2c_address_coverage=coverage.i2c_address,
            i2c_pullup_coverage=coverage.i2c_pullup_heuristic,
        )
        self.connector.require_resolved_coverage(
            connector_coverage=coverage.connector_coverage,
            return_distribution=coverage.connector_return_distribution,
        )
        if self.stm32_pin_map_coverage != coverage.stm32_pin_map:
            raise ValueError("STM32 candidates must use resolved pin-map coverage")
        if self.schematic_geometry != request_schematic_geometry:
            raise ValueError("Schematic geometry candidates must use the request's scan")
        expected_no_connect_markers = source_bound_schematic_no_connect_markers(
            request_schematic_geometry,
            coverage.geometry,
        )
        if self.connector.schematic_no_connect_markers != expected_no_connect_markers:
            raise ValueError("Connector candidates must use the source-bound no-connect projection")

    def require_current_source(
        self,
        *,
        observed: NetlistContract,
        netlist_sha256: Digest | None,
        electrical_contract_source_identity: ElectricalContractSourceIdentity | None,
    ) -> None:
        """Require this candidate bundle to belong to the active evaluation source."""
        if self.observed != observed:
            raise ValueError(
                "Prepared candidate inputs must use the request's observed native netlist"
            )
        if self.netlist_sha256 != netlist_sha256:
            raise ValueError("Prepared candidate inputs must use the request's netlist digest")
        if self.electrical_contract_source_identity != electrical_contract_source_identity:
            raise ValueError(
                "Prepared candidate inputs must use the request's electrical-contract identity"
            )
