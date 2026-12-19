"""Typed design-lint report output model."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal

from pydantic import Field, model_validator

from .can_peer_reference_models import CanPeerReferenceCoverageReport
from .component_peer_pin_models import ComponentPeerPinRuleCoverage
from .connector_coverage_models import ConnectorCoverageReport
from .connector_peer_pin_models import ConnectorPeerPinHeuristicCoverage
from .connector_return_distribution_models import ConnectorReturnDistributionCoverageReport
from .control_input_models import ControlInputBiasHeuristicCoverage
from .crystal_network_models import CrystalNetworkCoverageReport
from .design_lint_board_only_evidence import BoardOnlyLintEvidence
from .design_lint_connectivity_snapshot_models import DesignLintConnectivitySnapshot
from .design_lint_finding_models import (
    DesignLintFinding,
    DesignLintIgnore,
    DesignLintRuleOverride,
)
from .design_lint_mapped_topology_models import DesignLintMappedCheckRun
from .design_lint_report_catalog_validation import validate_catalogued_findings
from .design_lint_report_connector_board_side import validate_connector_board_side_findings
from .design_lint_report_connector_coverage_validation import (
    validate_connector_peer_pin_coverage,
)
from .design_lint_report_evidence_validation import validate_source_bound_evidence
from .design_lint_report_fingerprints import validate_finding_fingerprints
from .design_lint_report_ignores import validate_retained_ignores
from .design_lint_report_mapped_contact_sharing import validate_mapped_contact_sharing_findings
from .design_lint_report_mapped_signals import validate_mapped_signal_findings
from .design_lint_report_optocoupler_join import validate_optocoupler_join_findings
from .design_lint_report_pcb_evidence_validation import validate_pcb_source_consistency
from .design_lint_report_peer_coverage_validation import validate_peer_coverage
from .design_lint_report_power_input_groups import validate_power_input_group_findings
from .design_lint_report_power_input_output import validate_power_input_output_findings
from .design_lint_report_power_output_groups import validate_shared_power_outputs
from .design_lint_report_power_signal_driver import validate_supply_signal_drivers
from .design_lint_report_power_singleton import validate_power_singleton_findings
from .design_lint_report_relay_coil import validate_relay_coil_findings
from .design_lint_report_relay_contacts import validate_relay_contact_findings
from .design_lint_report_relay_diode import validate_relay_diode_findings
from .design_lint_report_schematic_markers import validate_schematic_marker_findings
from .design_lint_report_status import (
    validate_expired_policy_evidence,
    validate_finding_override_evidence,
    validate_finding_status,
    validate_policy_status,
    validate_stale_ignore_evidence,
)
from .design_lint_rule_models import DesignLintRuleCatalog
from .digital_peer_voltage_models import DigitalPeerVoltageRuleCoverage
from .external_protection_models import ExternalProtectionCoverageReport
from .i2c_address_models import I2cAddressCoverageReport
from .i2c_peer_reference_models import I2cPeerReferenceCoverageReport
from .i2c_pullup_models import I2cPullupHeuristicCoverage
from .i3c_peer_reference_models import I3cPeerReferenceCoverageReport
from .model_primitives import Digest, Identifier, NonEmptyText, RepositoryPath, StrictModel
from .pcb_component_inventory_models import PcbComponentInventoryCoverageReport
from .pcb_decoupling_models import PcbDecouplingCoverageReport
from .pcb_drc_models import PcbDifferentialPairRuleCoverageReport, PcbSignalPathRuleCoverageReport
from .pcb_keepout_models import (
    PcbKeepoutCoverageReport,
)
from .pcb_protection_path_models import PcbProtectionPathCoverageReport
from .pcb_reference_plane_models import PcbReferencePlaneCoverageReport
from .pcb_rf_antenna_models import PcbRfModuleAntennaCoverageReport
from .pcb_switching_loop_models import PcbSwitchingLoopCoverageReport
from .pcb_thermal_via_records import (
    PcbThermalViaCoverageReport,
)
from .pcb_touch_pad_clearance_models import PcbTouchPadClearanceCoverageReport
from .pcb_track_width_models import PcbTrackWidthCoverageReport
from .rc_filter_models import RcFilterCoverageReport
from .regulator_feedback_models import RegulatorFeedbackCoverageReport
from .rs485_peer_reference_models import Rs485PeerReferenceCoverageReport
from .schematic_geometry_models import SchematicGeometryCoverage
from .serial_peer_reference_models import SerialPeerReferenceCoverageReport
from .signal_divider_models import SignalDividerCoverageReport
from .spi_peer_reference_models import SpiPeerReferenceCoverageReport
from .stm32_pin_map_models import Stm32PinMapCoverageReport
from .usb_peer_reference_models import UsbPeerReferenceCoverageReport


class DesignLintReport(StrictModel):
    """Source-bound heuristic findings; neither a pinout nor electrical approval."""

    schema_version: Literal[
        "1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14"
    ] = "13"
    lane: Literal["DESIGN_LINT"] = "DESIGN_LINT"
    status: Literal["PASS", "REVIEW", "FAIL", "BLOCKED"]
    project_id: Identifier
    review_state: Literal["HEURISTIC"] = "HEURISTIC"
    build_authorized: Literal[False] = False
    source_hashes: Mapping[RepositoryPath, Digest] = Field(default_factory=dict)
    netlist_sha256: Digest | None = None
    connectivity_snapshot: DesignLintConnectivitySnapshot | None = None
    board_only_evidence: BoardOnlyLintEvidence | None = None
    native_summary: str | None = None
    native_status: Literal["PASS", "FAIL"] | None = None
    rule_catalog: DesignLintRuleCatalog | None = None
    project_manifest_sha256: Digest | None = None
    policy_path: RepositoryPath | None = None
    policy_sha256: Digest | None = None
    findings: tuple[DesignLintFinding, ...] = ()
    mapped_check_runs: tuple[DesignLintMappedCheckRun, ...] = ()
    digital_peer_voltage_coverage: tuple[DigitalPeerVoltageRuleCoverage, ...] = ()
    component_peer_pin_coverage: tuple[ComponentPeerPinRuleCoverage, ...] = ()
    usb_peer_reference_coverage: UsbPeerReferenceCoverageReport | None = None
    serial_peer_reference_coverage: SerialPeerReferenceCoverageReport | None = None
    i2c_peer_reference_coverage: I2cPeerReferenceCoverageReport | None = None
    i3c_peer_reference_coverage: I3cPeerReferenceCoverageReport | None = None
    spi_peer_reference_coverage: SpiPeerReferenceCoverageReport | None = None
    can_peer_reference_coverage: CanPeerReferenceCoverageReport | None = None
    rs485_peer_reference_coverage: Rs485PeerReferenceCoverageReport | None = None
    connector_peer_pin_coverage: ConnectorPeerPinHeuristicCoverage | None = None
    control_input_bias_coverage: ControlInputBiasHeuristicCoverage = Field(
        default_factory=ControlInputBiasHeuristicCoverage
    )
    i2c_pullup_heuristic_coverage: I2cPullupHeuristicCoverage = Field(
        default_factory=I2cPullupHeuristicCoverage
    )
    connector_coverage: ConnectorCoverageReport | None = None
    stm32_pin_map_coverage: Stm32PinMapCoverageReport = Field(
        default_factory=Stm32PinMapCoverageReport
    )
    schematic_geometry: SchematicGeometryCoverage = Field(default_factory=SchematicGeometryCoverage)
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
    stale_ignores: tuple[DesignLintIgnore, ...] = ()
    policy_ignores: tuple[DesignLintIgnore, ...] | None = None
    expired_ignores: tuple[DesignLintIgnore, ...] = ()
    expired_rule_overrides: tuple[DesignLintRuleOverride, ...] = ()
    review_date: str | None = None
    rule_overrides: tuple[DesignLintRuleOverride, ...] = ()
    issues: tuple[NonEmptyText, ...] = ()
    next_actions: tuple[NonEmptyText, ...] = ()

    @model_validator(mode="after")
    def findings_are_catalogued(self) -> DesignLintReport:
        if self.board_only_evidence is not None:
            if self.schema_version != "14":
                raise ValueError("Board-only evidence requires report schema 14")
            if self.netlist_sha256 is not None or self.connectivity_snapshot is not None:
                raise ValueError("Board-only evidence cannot claim schematic connectivity")
            self.board_only_evidence.validate_sources(self.source_hashes)
            if self.native_status is None or (
                self.native_status == "PASS"
                and self.board_only_evidence.native_drc_status != "PASS"
            ):
                raise ValueError("Board-only native status differs from DRC evidence")
        if self.schema_version in {"12", "13", "14"} and (self.policy_path is None) != (
            self.policy_sha256 is None
        ):
            raise ValueError("Lint policy path and digest must be retained together")
        validate_finding_status(self.status, self.findings)
        if self.schema_version in {"12", "13", "14"}:
            validate_policy_status(
                self.status, self.stale_ignores, self.expired_ignores, self.expired_rule_overrides
            )
            validate_expired_policy_evidence(
                self.review_date,
                self.expired_ignores,
                self.expired_rule_overrides,
                self.rule_overrides,
            )
            validate_stale_ignore_evidence(self.findings, self.stale_ignores)
            validate_finding_override_evidence(
                self.findings,
                self.rule_overrides,
                self.review_date,
                self.rule_catalog if self.schema_version in {"13", "14"} else None,
            )
        validate_schematic_marker_findings(self.source_hashes, self.findings)
        validate_source_bound_evidence(
            project_id=self.project_id,
            source_hashes=self.source_hashes,
            netlist_sha256=self.netlist_sha256,
            connectivity_snapshot=self.connectivity_snapshot,
            findings=self.findings,
            findings_complete=self.status != "BLOCKED" or bool(self.findings),
            i2c_address_coverage=self.i2c_address_coverage,
            external_protection_coverage=self.external_protection_coverage,
            crystal_network_coverage=self.crystal_network_coverage,
            regulator_feedback_coverage=self.regulator_feedback_coverage,
            signal_divider_coverage=self.signal_divider_coverage,
            rc_filter_coverage=self.rc_filter_coverage,
            connector_return_distribution=self.connector_return_distribution,
            connector_interface_catalog_sha256=(
                None
                if self.connector_coverage is None
                else self.connector_coverage.interface_catalog_sha256
            ),
            pcb_component_inventory=self.pcb_component_inventory,
            pcb_thermal_via_coverage=self.pcb_thermal_via_coverage,
            control_input_bias_coverage=self.control_input_bias_coverage,
            i2c_pullup_heuristic_coverage=self.i2c_pullup_heuristic_coverage,
            pcb_rf_module_antenna_coverage=self.pcb_rf_module_antenna_coverage,
            pcb_touch_pad_clearance_coverage=self.pcb_touch_pad_clearance_coverage,
            mapped_check_runs=self.mapped_check_runs,
        )
        validate_connector_board_side_findings(
            self.connector_coverage, self.connectivity_snapshot, self.findings
        )
        validate_mapped_contact_sharing_findings(
            self.connector_coverage, self.connectivity_snapshot, self.findings
        )
        validate_mapped_signal_findings(
            self.connector_coverage, self.connectivity_snapshot, self.findings
        )
        validate_relay_diode_findings(self.connectivity_snapshot, self.findings)
        validate_relay_contact_findings(self.connectivity_snapshot, self.findings)
        validate_relay_coil_findings(self.connectivity_snapshot, self.findings)
        validate_optocoupler_join_findings(self.connectivity_snapshot, self.findings)
        validate_power_input_output_findings(self.connectivity_snapshot, self.findings)
        validate_shared_power_outputs(self.connectivity_snapshot, self.findings)
        validate_supply_signal_drivers(self.connectivity_snapshot, self.findings)
        validate_power_input_group_findings(self.connectivity_snapshot, self.findings)
        validate_power_singleton_findings(self.connectivity_snapshot, self.findings)
        validate_peer_coverage(
            netlist_sha256=self.netlist_sha256,
            findings=self.findings,
            findings_complete=self.status != "BLOCKED" or bool(self.findings),
            digital_peer_voltage_coverage=self.digital_peer_voltage_coverage,
            component_peer_pin_coverage=self.component_peer_pin_coverage,
            usb_peer_reference_coverage=self.usb_peer_reference_coverage,
            serial_peer_reference_coverage=self.serial_peer_reference_coverage,
            i2c_peer_reference_coverage=self.i2c_peer_reference_coverage,
            i3c_peer_reference_coverage=self.i3c_peer_reference_coverage,
            spi_peer_reference_coverage=self.spi_peer_reference_coverage,
            can_peer_reference_coverage=self.can_peer_reference_coverage,
            rs485_peer_reference_coverage=self.rs485_peer_reference_coverage,
        )
        validate_connector_peer_pin_coverage(
            netlist_sha256=self.netlist_sha256,
            findings=self.findings,
            findings_complete=self.status != "BLOCKED" or bool(self.findings),
            connector_peer_pin_coverage=self.connector_peer_pin_coverage,
        )
        validate_pcb_source_consistency(
            (
                self.pcb_component_inventory,
                self.pcb_decoupling,
                self.pcb_differential_pair_rules,
                self.pcb_keepout_coverage,
                self.pcb_protection_path,
                self.pcb_reference_plane,
                self.pcb_rf_module_antenna_coverage,
                self.pcb_signal_path_rules,
                self.pcb_switching_loop,
                self.pcb_touch_pad_clearance_coverage,
                self.pcb_thermal_via_coverage,
                self.pcb_track_width,
            ),
            report_netlist_sha256=self.netlist_sha256,
            netlist_reports=(
                self.pcb_component_inventory,
                self.pcb_decoupling,
                self.pcb_keepout_coverage,
                self.pcb_protection_path,
                self.pcb_reference_plane,
                self.pcb_rf_module_antenna_coverage,
                self.pcb_switching_loop,
                self.pcb_touch_pad_clearance_coverage,
                self.pcb_thermal_via_coverage,
                self.pcb_track_width,
            ),
        )
        validate_catalogued_findings(
            rule_catalog=self.rule_catalog,
            findings=self.findings,
        )
        if self.schema_version in {"12", "13", "14"}:
            validate_finding_fingerprints(self.findings)
        if self.schema_version in {"13", "14"}:
            validate_retained_ignores(
                self.findings,
                self.policy_ignores,
                self.stale_ignores,
                self.expired_ignores,
                self.review_date,
            )
        return self
