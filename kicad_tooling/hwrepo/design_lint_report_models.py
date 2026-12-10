"""Typed design-lint report output model."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import AliasChoices, Field

from .can_peer_reference_models import CanPeerReferenceCoverageReport
from .component_peer_pin_models import ComponentPeerPinRuleCoverage
from .connector_coverage_models import ConnectorCoverageReport
from .connector_peer_pin_models import ConnectorPeerPinHeuristicCoverage
from .connector_return_distribution_models import ConnectorReturnDistributionCoverageReport
from .connector_scope_singleton_report_source_models import ConnectorScopeSingletonReportSourceScan
from .control_candidate_report_source_models import ControlCandidateReportSourceScan
from .control_input_models import ControlInputBiasHeuristicCoverage
from .crystal_network_models import CrystalNetworkCoverageReport
from .design_lint_connectivity_snapshot_models import DesignLintConnectivitySnapshot
from .design_lint_finding_models import (
    DesignLintFinding,
    DesignLintIgnore,
    DesignLintRuleOverride,
)
from .design_lint_mapped_topology_models import DesignLintMappedCheckRun
from .design_lint_report_native_evidence_models import NativeNetlistReportEvidence
from .design_lint_report_status_models import ReportStatusBasis
from .design_lint_report_status_validation import (
    ReportSchemaVersion,
)
from .design_lint_report_validation_model import DesignLintReportValidationModel
from .design_lint_rule_models import DesignLintRuleCatalog
from .digital_peer_voltage_models import DigitalPeerVoltageRuleCoverage
from .external_protection_models import ExternalProtectionCoverageReport
from .i2c_address_models import I2cAddressCoverageReport
from .i2c_peer_reference_models import I2cPeerReferenceCoverageReport
from .i2c_pullup_models import I2cPullupHeuristicCoverage
from .i2c_pullup_report_source_models import I2cPullupCandidateReportSourceScan
from .led_current_range_report_source_models import LedCurrentRangeCandidateReportSourceScan
from .model_primitives import Digest, Identifier, NonEmptyText, RepositoryPath
from .netlist_candidate_report_source_models import NetlistCandidateReportSourceScan
from .oscillator_output_path_report_source_models import OscillatorPathReportScan
from .pcb_component_inventory_models import PcbComponentInventoryCoverageReport
from .pcb_decoupling_models import PcbDecouplingCoverageReport
from .pcb_drc_global_severity_report_source_models import (
    PcbDrcGlobalSeverityReportSourceScan,
)
from .pcb_drc_models import PcbDifferentialPairRuleCoverageReport, PcbSignalPathRuleCoverageReport
from .pcb_dru_rule_report_source_models import PcbDruRuleReportSourceScan
from .pcb_keepout_models import (
    PcbKeepoutCoverageReport,
)
from .pcb_protection_path_models import PcbProtectionPathCoverageReport
from .pcb_reference_plane_models import PcbReferencePlaneCoverageReport
from .pcb_rf_antenna_models import PcbRfModuleAntennaCoverageReport
from .pcb_switching_loop_models import PcbSwitchingLoopCoverageReport
from .pcb_thermal_pad_scope_report_source_models import PcbThermalPadScopeReportSourceScan
from .pcb_thermal_via_models import PcbThermalViaCoverageReport
from .pcb_touch_pad_clearance_models import PcbTouchPadClearanceCoverageReport
from .pcb_track_width_models import PcbTrackWidthCoverageReport
from .power_path_report_source_models import PowerPathCandidateReportSourceScan
from .power_sequence_report_source_models import PowerSequenceCandidateReportSourceScan
from .rc_filter_models import RcFilterCoverageReport
from .regulator_feedback_models import RegulatorFeedbackCoverageReport
from .rs485_peer_reference_models import Rs485PeerReferenceCoverageReport
from .same_voltage_power_input_report_models import SameVoltagePowerInputSplitSource
from .schematic_geometry_models import SchematicGeometryCoverage
from .schematic_geometry_report_source_models import SchematicGeometryReportSource
from .serial_peer_reference_models import SerialPeerReferenceCoverageReport
from .signal_divider_models import SignalDividerCoverageReport
from .source_state_models import (
    SerializedPathDigestInventory,
)
from .spi_peer_reference_models import SpiPeerReferenceCoverageReport
from .stm32_pin_map_models import Stm32PinMapCoverageReport
from .usb_peer_reference_models import UsbPeerReferenceCoverageReport


class DesignLintReport(DesignLintReportValidationModel):
    """Source-bound heuristic findings; neither a pinout nor electrical approval."""

    schema_version: ReportSchemaVersion = "12"
    lane: Literal["DESIGN_LINT"] = "DESIGN_LINT"
    status: Literal["PASS", "REVIEW", "FAIL", "BLOCKED"]
    project_id: Identifier
    review_state: Literal["HEURISTIC"] = "HEURISTIC"
    build_authorized: Literal[False] = False
    source_hashes: SerializedPathDigestInventory = Field(default_factory=dict)
    netlist_sha256: Digest | None = None
    connectivity_snapshot: DesignLintConnectivitySnapshot | None = None
    native_summary: str | None = None
    native_status: Literal["PASS", "FAIL"] | None = None
    native_netlist_evidence: NativeNetlistReportEvidence | None = None
    rule_catalog: DesignLintRuleCatalog | None = None
    project_manifest_sha256: Digest | None = None
    policy_path: RepositoryPath | None = None
    policy_sha256: Digest | None = None
    findings: tuple[DesignLintFinding, ...] = ()
    mapped_check_runs: tuple[DesignLintMappedCheckRun, ...] = ()
    power_path_candidate_source_scan: PowerPathCandidateReportSourceScan | None = None
    power_sequence_candidate_source_scan: PowerSequenceCandidateReportSourceScan | None = None
    pcb_drc_global_severity_source_scan: PcbDrcGlobalSeverityReportSourceScan | None = None
    pcb_dru_rule_report_source_scan: PcbDruRuleReportSourceScan | None = None
    oscillator_output_path_candidate_source_scan: OscillatorPathReportScan | None = None
    led_current_range_candidate_source_scan: LedCurrentRangeCandidateReportSourceScan | None = None
    same_voltage_power_input_sources: tuple[SameVoltagePowerInputSplitSource, ...] | None = None
    digital_peer_voltage_coverage: tuple[DigitalPeerVoltageRuleCoverage, ...] = ()
    component_peer_pin_coverage: tuple[ComponentPeerPinRuleCoverage, ...] = ()
    usb_peer_reference_coverage: UsbPeerReferenceCoverageReport | None = None
    serial_peer_reference_coverage: SerialPeerReferenceCoverageReport | None = None
    i2c_peer_reference_coverage: I2cPeerReferenceCoverageReport | None = None
    spi_peer_reference_coverage: SpiPeerReferenceCoverageReport | None = None
    can_peer_reference_coverage: CanPeerReferenceCoverageReport | None = None
    rs485_peer_reference_coverage: Rs485PeerReferenceCoverageReport | None = None
    connector_peer_pin_coverage: ConnectorPeerPinHeuristicCoverage | None = None
    control_input_bias_coverage: ControlInputBiasHeuristicCoverage = Field(
        default_factory=ControlInputBiasHeuristicCoverage
    )
    control_candidate_source_scan: ControlCandidateReportSourceScan | None = None
    i2c_pullup_heuristic_coverage: I2cPullupHeuristicCoverage = Field(
        default_factory=I2cPullupHeuristicCoverage
    )
    i2c_pullup_candidate_scan: I2cPullupCandidateReportSourceScan | None = None
    connector_coverage: ConnectorCoverageReport | None = None
    connector_scope_singleton_source_scan: ConnectorScopeSingletonReportSourceScan | None = None
    # Keep the historical serialized key while exposing a generic internal route.
    protocol_candidate_source_scan: Annotated[
        NetlistCandidateReportSourceScan | None,
        Field(
            validation_alias=AliasChoices(
                "protocol_candidate_source_scan",
                "i3c_candidate_source_scan",
            )
        ),
    ] = None
    # Keep the historical serialized key while exposing a generic internal route.
    stm32_pin_map_coverage: Stm32PinMapCoverageReport = Field(
        default_factory=Stm32PinMapCoverageReport
    )
    schematic_geometry: SchematicGeometryCoverage = Field(default_factory=SchematicGeometryCoverage)
    schematic_geometry_source: SchematicGeometryReportSource | None = None
    i2c_address_coverage: I2cAddressCoverageReport = Field(default_factory=I2cAddressCoverageReport)
    external_protection_coverage: ExternalProtectionCoverageReport = Field(
        default_factory=ExternalProtectionCoverageReport
    )
    crystal_network_coverage: CrystalNetworkCoverageReport = Field(
        default_factory=CrystalNetworkCoverageReport
    )
    regulator_feedback_coverage: RegulatorFeedbackCoverageReport = Field(
        default_factory=RegulatorFeedbackCoverageReport
    )
    signal_divider_coverage: SignalDividerCoverageReport = Field(
        default_factory=SignalDividerCoverageReport
    )
    rc_filter_coverage: RcFilterCoverageReport = Field(default_factory=RcFilterCoverageReport)
    connector_return_distribution: ConnectorReturnDistributionCoverageReport = Field(
        default_factory=ConnectorReturnDistributionCoverageReport
    )
    pcb_decoupling: PcbDecouplingCoverageReport = Field(default_factory=PcbDecouplingCoverageReport)
    pcb_component_inventory: PcbComponentInventoryCoverageReport = Field(
        default_factory=PcbComponentInventoryCoverageReport
    )
    pcb_protection_path: PcbProtectionPathCoverageReport = Field(
        default_factory=PcbProtectionPathCoverageReport
    )
    pcb_track_width: PcbTrackWidthCoverageReport = Field(
        default_factory=PcbTrackWidthCoverageReport
    )
    pcb_reference_plane: PcbReferencePlaneCoverageReport = Field(
        default_factory=PcbReferencePlaneCoverageReport
    )
    pcb_switching_loop: PcbSwitchingLoopCoverageReport = Field(
        default_factory=PcbSwitchingLoopCoverageReport
    )
    pcb_differential_pair_rules: PcbDifferentialPairRuleCoverageReport = Field(
        default_factory=PcbDifferentialPairRuleCoverageReport
    )
    pcb_signal_path_rules: PcbSignalPathRuleCoverageReport = Field(
        default_factory=PcbSignalPathRuleCoverageReport
    )
    pcb_keepout_coverage: PcbKeepoutCoverageReport = Field(default_factory=PcbKeepoutCoverageReport)
    pcb_rf_module_antenna_coverage: PcbRfModuleAntennaCoverageReport = Field(
        default_factory=PcbRfModuleAntennaCoverageReport
    )
    pcb_touch_pad_clearance_coverage: PcbTouchPadClearanceCoverageReport = Field(
        default_factory=PcbTouchPadClearanceCoverageReport
    )
    pcb_thermal_via_coverage: PcbThermalViaCoverageReport = Field(
        default_factory=PcbThermalViaCoverageReport
    )
    pcb_thermal_pad_scope_source_scan: PcbThermalPadScopeReportSourceScan | None = None
    stale_ignores: tuple[DesignLintIgnore, ...] = ()
    rule_overrides: tuple[DesignLintRuleOverride, ...] = ()
    status_basis: ReportStatusBasis | None = None
    issues: tuple[NonEmptyText, ...] = ()
    next_actions: tuple[NonEmptyText, ...] = ()

    @property
    def netlist_candidate_source_scan(self) -> NetlistCandidateReportSourceScan | None:
        """Return the shared source input retained under its legacy report key."""
        return self.protocol_candidate_source_scan
