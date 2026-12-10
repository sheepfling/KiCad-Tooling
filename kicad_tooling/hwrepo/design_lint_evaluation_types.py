"""Typed context for deterministic design-lint report disposition."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Literal, TypedDict

from .bus_signal_pairs import (
    ComplementaryPinFunctionAliasResolution,
)
from .can_peer_reference_models import CanPeerReferenceCoverageReport
from .component_peer_pin_models import ComponentPeerPinRuleCoverage
from .component_roles import ComponentRoleResolution
from .connector_peer_pin_models import ConnectorPeerPinHeuristicCoverage
from .connector_scope_singleton_report_source_models import (
    ConnectorScopeSingletonReportSourceScan,
)
from .contract_coach_models import ContractCoachReport
from .control_candidate_report_source_models import ControlCandidateReportSourceScan
from .control_input_models import ControlInputBiasHeuristicCoverage
from .design_lint_candidate_inputs import DesignLintCandidateInputs
from .design_lint_component_coverage import ComponentMapCoverageInputs
from .design_lint_connectivity_snapshot_models import DesignLintConnectivitySnapshotContext
from .design_lint_evaluation_native_evidence import (
    native_netlist_report_evidence_for_project,
)
from .design_lint_finding_models import (
    DesignLintFinding,
    DesignLintIgnore,
)
from .design_lint_mapped_topology_models import DesignLintMappedCheckRun
from .design_lint_pcb_coverage_policy import (
    PcbMappedCoverageInputs,
    PcbMappedCoveragePolicyState,
)
from .design_lint_pcb_drc_candidate_binding import PcbDrcCandidateSourceIdentity
from .design_lint_pcb_geometry_coverage_policy import (
    PcbInputCoverageInputs,
    PcbInputCoveragePolicyState,
)
from .design_lint_pcb_inputs import (
    PcbCandidateInputs,
    PcbMeasurementCandidateInputs,
    PcbRequirementCandidateInputs,
    PcbThermalViaCandidateInputs,
)
from .design_lint_peer_evaluation import PeerDesignLintEvidence, PeerDesignLintScanInputs
from .design_lint_peer_inputs import PeerCandidateInputs
from .design_lint_policy_models import DesignLintPolicy
from .design_lint_report_evidence_validation import (
    ProjectPolicySourceIdentity,
    ReportSourceIdentityEvidence,
)
from .design_lint_report_models import DesignLintReport
from .design_lint_report_native_evidence_models import NativeNetlistReportEvidence
from .design_lint_report_status_evidence import DesignLintResolvedCoverage
from .design_lint_report_status_validation import (
    CURRENT_DESIGN_LINT_REPORT_SCHEMA_VERSION,
    PCB_DRC_EXCLUSION_REPORT_SCHEMA_VERSION,
    PCB_DRC_GLOBAL_SEVERITY_REPORT_SCHEMA_VERSION,
    PCB_DRU_RULE_REPORT_SCHEMA_VERSION,
    PCB_THERMAL_PAD_SCOPE_REPORT_SCHEMA_VERSION,
    PRE_GLOBAL_PCB_DRC_SEVERITY_REPORT_SCHEMA_VERSION,
    ReportSchemaVersion,
)
from .design_lint_rule_mode_index import DesignLintRuleModeIndex
from .design_lint_types import Candidate
from .electrical_contract_peer_context_binding import ElectricalContractPeerContextBinding
from .electrical_contract_source_binding import ElectricalContractSourceIdentity
from .i2c_pullup_report_source_models import I2cPullupCandidateReportSourceScan
from .interface_catalog_models import InterfaceCatalogSourceIdentity
from .led_current_range_report_source_models import LedCurrentRangeCandidateReportSourceScan
from .native_netlist_evidence_models import NativeNetlistEvidenceIdentity
from .netlist_candidate_report_source_models import NetlistCandidateReportSourceScan
from .oscillator_output_path_report_source_models import (
    OscillatorOutputPathCandidateReportSourceScan,
)
from .peer_reference_candidate_keys import (
    PeerReferenceCandidate,
    validate_peer_reference_candidate_partition,
)
from .power_path_report_source_models import PowerPathCandidateReportSourceScan
from .power_sequence_report_source_models import PowerSequenceCandidateReportSourceScan
from .project_models import ProjectKind
from .same_voltage_power_input_report_models import SameVoltagePowerInputSplitSource


class LegacyDesignLintEvaluationArguments(TypedDict, total=False):
    """Keyword-only evaluator inputs retained by the compatibility adapter."""

    pcb_dru_rule_candidates: tuple[Candidate, ...]
    pcb_native_drc_candidates: tuple[Candidate, ...]
    current_pcb_drc_source_identity: PcbDrcCandidateSourceIdentity | None
    pcb_drc_global_severity_source_scan: PcbDrcGlobalSeverityReportSourceScan | None
    pcb_dru_rule_report_source_scan: PcbDruRuleReportSourceScan | None
    pcb_drc_exclusion_report_source_scan: PcbDrcExclusionReportSourceScan | None
    current_interface_catalog_source_identity: InterfaceCatalogSourceIdentity | None
    pcb_thermal_via_coverage: PcbThermalViaCoverageReport | None
    electrical_contract_source_identity: ElectricalContractSourceIdentity | None


from .digital_peer_voltage_models import DigitalPeerVoltageRuleCoverage
from .external_protection_models import ExternalProtectionCoverageReport
from .i2c_peer_reference_models import I2cPeerReferenceCoverageReport
from .i2c_pullup_models import I2cPullupHeuristicCoverage
from .model_primitives import (
    Digest,
    RepositoryPath,
)
from .pcb_component_inventory_models import PcbComponentInventoryCoverageReport
from .pcb_decoupling_models import PcbDecouplingCoverageReport
from .pcb_drc_exclusion_report_source_models import PcbDrcExclusionReportSourceScan
from .pcb_drc_global_severity_report_source_models import (
    PcbDrcGlobalSeverityReportSourceScan,
)
from .pcb_dru_rule_report_source_models import PcbDruRuleReportSourceScan
from .pcb_thermal_pad_scope_report_source_models import PcbThermalPadScopeReportSourceScan
from .pcb_thermal_via_models import PcbThermalViaCoverageReport
from .pcb_track_width_models import PcbTrackWidthCoverageReport
from .rs485_peer_reference_models import Rs485PeerReferenceCoverageReport
from .schematic_geometry import SchematicGeometryScan
from .schematic_geometry_models import SchematicGeometryCoverage
from .schematic_geometry_report_source_models import SchematicGeometryReportSource
from .serial_peer_reference_models import SerialPeerReferenceCoverageReport
from .source_state_models import SourceHashInventory, freeze_path_digest_inventory
from .spi_participants import SpiRosterContext
from .spi_peer_reference_models import SpiPeerReferenceCoverageReport
from .stm32_pin_map_models import Stm32PinMapCoverageReport
from .usb_c_ports import UsbCPortRosterContext
from .usb_peer_reference_models import UsbPeerReferenceCoverageReport


@dataclass(frozen=True, slots=True)
class DesignLintEvaluationRequest:
    """Public evaluation inputs grouped for the staged lint workflow."""

    project_id: str
    coach: ContractCoachReport
    policy: DesignLintPolicy
    component_map_coverage: ComponentMapCoverageInputs
    schematic_geometry: SchematicGeometryScan | None = None
    geometry_coverage: SchematicGeometryCoverage | None = None
    external_protection_coverage: ExternalProtectionCoverageReport | None = None
    pcb_decoupling_coverage: PcbDecouplingCoverageReport | None = None
    pcb_component_inventory_coverage: PcbComponentInventoryCoverageReport | None = None
    pcb_track_width_coverage: PcbTrackWidthCoverageReport | None = None
    stm32_pin_map_coverage: Stm32PinMapCoverageReport | None = None
    current_stm32_ioc_source_hashes: SourceHashInventory = field(
        default_factory=lambda: dict[RepositoryPath, Digest]()
    )
    spi_roster: SpiRosterContext | None = None
    usb_c_port_roster: UsbCPortRosterContext | None = None
    control_input_bias_coverage: ControlInputBiasHeuristicCoverage | None = None
    i2c_pullup_heuristic_coverage: I2cPullupHeuristicCoverage | None = None
    electrical_contract_source_identity: ElectricalContractSourceIdentity | None = None
    peer_scan_inputs: PeerDesignLintScanInputs = field(default_factory=PeerDesignLintScanInputs)
    pcb_input_coverage: PcbInputCoverageInputs = field(default_factory=PcbInputCoverageInputs)
    pcb_mapped_coverage: PcbMappedCoverageInputs = field(default_factory=PcbMappedCoverageInputs)
    pcb_dru_rule_candidates: tuple[Candidate, ...] = ()
    pcb_native_drc_candidates: tuple[Candidate, ...] = ()
    current_pcb_drc_source_identity: PcbDrcCandidateSourceIdentity | None = None
    pcb_drc_global_severity_source_scan: PcbDrcGlobalSeverityReportSourceScan | None = None
    pcb_dru_rule_report_source_scan: PcbDruRuleReportSourceScan | None = None
    pcb_drc_exclusion_report_source_scan: PcbDrcExclusionReportSourceScan | None = None
    current_interface_catalog_source_identity: InterfaceCatalogSourceIdentity | None = None
    project_policy_identity: ProjectPolicySourceIdentity | None = None
    connectivity_snapshot_context: DesignLintConnectivitySnapshotContext | None = None
    native_netlist_evidence_identity: NativeNetlistEvidenceIdentity | None = None
    rule_modes: DesignLintRuleModeIndex | None = None

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "current_stm32_ioc_source_hashes",
            freeze_path_digest_inventory(self.current_stm32_ioc_source_hashes),
        )
        object.__setattr__(self, "pcb_dru_rule_candidates", tuple(self.pcb_dru_rule_candidates))
        object.__setattr__(
            self,
            "pcb_native_drc_candidates",
            tuple(self.pcb_native_drc_candidates),
        )
        scan = self.pcb_drc_global_severity_source_scan
        if scan is not None and scan.state not in {
            "OUT_OF_SCOPE_PROJECT_KIND",
            "UNSUPPORTED_KICAD_VERSION",
        }:
            source_digest = self.coach.source_hashes.get(scan.project_path)
            if scan.source_sha256 is not None and source_digest != scan.source_sha256:
                raise ValueError("Global PCB DRC source scan must match coach source hashes")
            if scan.source_sha256 is None and source_digest is not None:
                raise ValueError("Unbound global PCB DRC settings cannot be in coach source hashes")
        dru_scan = self.pcb_dru_rule_report_source_scan
        if dru_scan is not None:
            source_digest = self.coach.source_hashes.get(dru_scan.rule_source_path)
            if dru_scan.rule_source_sha256 is not None and source_digest != (
                dru_scan.rule_source_sha256
            ):
                raise ValueError("Custom PCB DRC source scan must match coach source hashes")
            if dru_scan.rule_source_sha256 is None and source_digest is not None:
                raise ValueError("Unbound custom PCB DRC rules cannot be in coach source hashes")
        exclusion_scan = self.pcb_drc_exclusion_report_source_scan
        if exclusion_scan is not None and exclusion_scan.state not in {
            "OUT_OF_SCOPE_PROJECT_KIND",
            "UNSUPPORTED_KICAD_VERSION",
        }:
            source_digest = self.coach.source_hashes.get(exclusion_scan.project_path)
            if exclusion_scan.source_sha256 is not None and source_digest != (
                exclusion_scan.source_sha256
            ):
                raise ValueError("PCB DRC exclusion scan must match coach source hashes")
            if exclusion_scan.source_sha256 is None and source_digest is not None:
                raise ValueError("Unbound PCB DRC exclusions cannot be in coach source hashes")
        if self.rule_modes is not None and self.rule_modes.policy != self.policy:
            raise ValueError("Evaluation rule modes belong to a different policy snapshot")
        if (
            self.project_policy_identity is not None
            and self.project_policy_identity.project_id != self.project_id
        ):
            raise ValueError("Project policy identity must belong to the selected project")
        native_netlist_report_evidence_for_project(
            requested_project_id=self.project_id,
            coach=self.coach,
            artifact_identity=self.native_netlist_evidence_identity,
        )

    @property
    def native_netlist_report_evidence(self) -> NativeNetlistReportEvidence | None:
        """Route captured hashes only when coach provenance matches this project."""
        return native_netlist_report_evidence_for_project(
            requested_project_id=self.project_id,
            coach=self.coach,
            artifact_identity=self.native_netlist_evidence_identity,
        )

    @property
    def report_schema_version(self) -> ReportSchemaVersion:
        """Select the report contract requiring current design-lint source rows."""
        if (
            self.coach.observed is not None
            and self.pcb_drc_global_severity_source_scan is not None
            and self.pcb_dru_rule_report_source_scan is not None
            and self.pcb_drc_exclusion_report_source_scan is not None
        ):
            return PCB_THERMAL_PAD_SCOPE_REPORT_SCHEMA_VERSION
        if self.pcb_drc_exclusion_report_source_scan is not None:
            return PCB_DRC_EXCLUSION_REPORT_SCHEMA_VERSION
        if self.pcb_dru_rule_report_source_scan is not None:
            return PCB_DRU_RULE_REPORT_SCHEMA_VERSION
        if self.pcb_drc_global_severity_source_scan is not None:
            return PCB_DRC_GLOBAL_SEVERITY_REPORT_SCHEMA_VERSION
        if self.coach.project_kind is not None and self.coach.project_kind not in {
            ProjectKind.PCB,
            ProjectKind.PCB_ONLY,
        }:
            return PRE_GLOBAL_PCB_DRC_SEVERITY_REPORT_SCHEMA_VERSION
        return CURRENT_DESIGN_LINT_REPORT_SCHEMA_VERSION


@dataclass(frozen=True, slots=True)
class DesignLintEvaluationPreparation:
    """Policy-resolved evidence and rule modes before theme candidate scans."""

    request: DesignLintEvaluationRequest
    peer_context_binding: ElectricalContractPeerContextBinding
    source_hashes: Mapping[RepositoryPath, Digest]
    input_pcb_coverage: PcbInputCoveragePolicyState
    mapped_pcb_coverage: PcbMappedCoveragePolicyState
    coverage: DesignLintResolvedCoverage
    candidate_inputs: DesignLintCandidateInputs
    peer_evidence: PeerDesignLintEvidence
    component_role_resolution: ComponentRoleResolution
    complementary_alias_resolution: ComplementaryPinFunctionAliasResolution
    rule_modes: DesignLintRuleModeIndex

    def __post_init__(self) -> None:
        observed = self.request.coach.observed
        if observed is None:
            raise ValueError(
                "Prepared component-role and alias resolutions require the observed netlist"
            )
        if self.request.spi_roster != self.peer_context_binding.spi_roster:
            raise ValueError("Prepared SPI roster must be the admitted peer-context roster")
        if self.request.usb_c_port_roster != self.peer_context_binding.usb_c_port_roster:
            raise ValueError("Prepared USB-C roster must be the admitted peer-context roster")
        if self.request.peer_scan_inputs != self.peer_context_binding.peer_scan_inputs:
            raise ValueError("Prepared peer inputs must be the admitted peer-context inputs")
        if self.request.rule_modes is not None and self.rule_modes is not self.request.rule_modes:
            raise ValueError("Prepared evaluation must retain the request's rule-mode index")
        if self.rule_modes.policy != self.request.policy:
            raise ValueError("Prepared rule modes must retain the request's policy snapshot")
        if self.candidate_inputs.catalog is not self.rule_modes.catalog:
            raise ValueError("Prepared candidates must share the rule-mode catalog")
        self.candidate_inputs.require_current_source(
            observed=observed,
            netlist_sha256=self.request.coach.netlist_sha256,
            electrical_contract_source_identity=self.request.electrical_contract_source_identity,
        )
        self.candidate_inputs.require_resolved_coverage(
            self.coverage,
            request_schematic_geometry=self.request.schematic_geometry,
        )
        self.candidate_inputs.power.require_policy_projection(self.request.policy)
        self.candidate_inputs.bus.require_policy_projection(self.request.policy)
        self.candidate_inputs.connector.require_policy_projection(
            self.request.policy,
            power_output_review_enabled=(
                self.rule_modes.mode_for("connector.unconnected_power_output") != "off"
            ),
        )
        self.candidate_inputs.component.require_peer_power_output_mode(
            enabled=(self.rule_modes.mode_for("component.peer_power_output_unconnected") != "off")
        )
        self.candidate_inputs.usb_data_path.require_current_map(
            self.request.policy.usb_data_path_map
        )
        project_kind = self.request.coach.project_kind
        expected_pcb_candidates = PcbCandidateInputs(
            component_inventory=self.coverage.pcb_component_inventory,
            measurements=PcbMeasurementCandidateInputs(
                decoupling=self.input_pcb_coverage.decoupling,
                protection_path=self.mapped_pcb_coverage.protection_path,
                track_width=self.mapped_pcb_coverage.track_width,
                reference_plane=self.mapped_pcb_coverage.reference_plane,
                thermal_via=PcbThermalViaCandidateInputs(
                    coverage=self.input_pcb_coverage.thermal_via,
                    authored_map=self.request.policy.pcb_thermal_via_map,
                ),
            ),
            requirements=PcbRequirementCandidateInputs(
                switching_loop=self.coverage.pcb_switching_loop,
                differential_pair=self.coverage.pcb_differential_pair,
                signal_path=self.input_pcb_coverage.signal_path,
                keepout=self.input_pcb_coverage.keepout,
                rf_antenna=self.input_pcb_coverage.rf_antenna,
                touch_pad_clearance=self.input_pcb_coverage.touch_pad_clearance,
            ),
            is_pcb_project=project_kind in {ProjectKind.PCB, ProjectKind.PCB_ONLY},
            dru_rule_candidates=self.request.pcb_dru_rule_candidates,
            native_drc_candidates=self.request.pcb_native_drc_candidates,
        )
        if self.candidate_inputs.pcb != expected_pcb_candidates:
            raise ValueError(
                "Prepared PCB candidates must match admitted coverage and project inputs"
            )
        bound_connector_coverage = self.request.component_map_coverage.connector_coverage
        if self.coverage.connector_coverage is not bound_connector_coverage:
            raise ValueError("Prepared coverage must preserve the bound connector coverage")
        if self.candidate_inputs.connector.coverage is not bound_connector_coverage:
            raise ValueError("Prepared connector candidates must share the bound coverage")
        self.component_role_resolution.require_source(
            observed,
            self.request.policy.component_role_map,
            self.request.coach.netlist_sha256,
        )
        self.complementary_alias_resolution.require_source(
            observed,
            self.request.coach.netlist_sha256,
        )
        self.complementary_alias_resolution.require_current_map(
            self.request.policy.complementary_pin_function_alias_map
        )
        if (
            self.candidate_inputs.bus.complementary_alias_resolution
            != self.complementary_alias_resolution
        ):
            raise ValueError("Prepared candidates must share the resolved complementary alias map")
        self.peer_evidence.require_current_source(
            observed=observed,
            netlist_sha256=self.request.coach.netlist_sha256,
            connector_coverage=self.request.component_map_coverage.connector_coverage,
            inputs=self.request.peer_scan_inputs,
            usb_data_path_map=self.request.policy.usb_data_path_map,
            rule_modes=self.rule_modes,
        )
        expected_peer_candidates = PeerCandidateInputs(
            digital_voltage_context=self.request.peer_scan_inputs.digital_peer_voltage_context,
            digital_voltage_scan=self.peer_evidence.digital_peer_voltage_scan,
            usb_reference_scan=self.peer_evidence.usb_peer_reference_scan,
            serial_reference_scan=self.peer_evidence.serial_peer_reference_scan,
            serial_roster=self.request.peer_scan_inputs.serial_peer_roster,
            usb_c_port_roster=self.request.usb_c_port_roster,
            netlist_sha256=self.request.coach.netlist_sha256,
        )
        if self.candidate_inputs.peer != expected_peer_candidates:
            raise ValueError("Prepared peer candidates must match admitted contexts and evidence")
        if (
            self.candidate_inputs.component.peer_pin_assignment_scans
            != self.peer_evidence.peer_pin_assignment_scans
        ):
            raise ValueError("Prepared component-peer candidates must share peer-scan evidence")
        if (
            self.candidate_inputs.reviewed_connector_references
            != self.peer_evidence.reviewed_connector_references
        ):
            raise ValueError("Prepared candidates must share the admitted connector scope")
        expected_peer_bus_inputs = (
            self.peer_evidence.i2c_peer_reference_scan,
            self.request.spi_roster,
            self.peer_evidence.spi_peer_reference_scan,
            self.peer_evidence.can_peer_reference_scan,
            self.peer_evidence.rs485_peer_reference_scan,
        )
        current_peer_bus_inputs = (
            self.candidate_inputs.bus.i2c_peer_reference_scan,
            self.candidate_inputs.bus.spi_roster,
            self.candidate_inputs.bus.spi_peer_reference_scan,
            self.candidate_inputs.bus.can_peer_reference_scan,
            self.candidate_inputs.bus.rs485_peer_reference_scan,
        )
        if current_peer_bus_inputs != expected_peer_bus_inputs:
            raise ValueError("Prepared bus candidates must share admitted peer evidence")
        object.__setattr__(self, "source_hashes", MappingProxyType(dict(self.source_hashes)))


@dataclass(frozen=True, slots=True)
class DesignLintEvaluationPreparationResult:
    """Either the preparation stage is complete or it produced an early report."""

    prepared: DesignLintEvaluationPreparation | None = None
    report: DesignLintReport | None = None

    def __post_init__(self) -> None:
        """Require one unambiguous preparation outcome."""
        if (self.prepared is None) == (self.report is None):
            raise ValueError("Preparation result must contain exactly one of prepared or report")


@dataclass(frozen=True, slots=True)
class DesignLintEvaluationCandidates:
    """Theme candidates and peer coverage found from prepared evidence."""

    items: tuple[Candidate, ...]
    connector_peer_pin_coverage: ConnectorPeerPinHeuristicCoverage | None
    component_peer_pin_coverage: tuple[ComponentPeerPinRuleCoverage, ...]
    digital_peer_voltage_coverage: tuple[DigitalPeerVoltageRuleCoverage, ...]
    usb_peer_reference_coverage: UsbPeerReferenceCoverageReport | None
    serial_peer_reference_coverage: SerialPeerReferenceCoverageReport | None
    i2c_peer_reference_coverage: I2cPeerReferenceCoverageReport | None
    spi_peer_reference_coverage: SpiPeerReferenceCoverageReport | None
    can_peer_reference_coverage: CanPeerReferenceCoverageReport | None
    rs485_peer_reference_coverage: Rs485PeerReferenceCoverageReport | None
    mapped_check_runs: tuple[DesignLintMappedCheckRun, ...]
    peer_reference_candidates: tuple[PeerReferenceCandidate, ...] = ()
    same_voltage_power_input_sources: tuple[SameVoltagePowerInputSplitSource, ...] = ()

    def __post_init__(self) -> None:
        """Keep typed peer identities attached to the candidate group."""
        validate_peer_reference_candidate_partition(self.items, self.peer_reference_candidates)


@dataclass(frozen=True, slots=True)
class DesignLintFindingDisposition:
    """Resolved finding list and ignore fingerprints observed in this evaluation."""

    seen: frozenset[str]
    findings: tuple[DesignLintFinding, ...]
    stale_ignores: tuple[DesignLintIgnore, ...] = ()
    issue: str | None = None


@dataclass(frozen=True, slots=True)
class DesignLintEvaluationReportInput:
    """All independently resolved evidence needed to finalize one lint report."""

    source_identity: ReportSourceIdentityEvidence
    native_summary: str | None
    native_status: Literal["PASS", "FAIL"] | None
    rule_modes: DesignLintRuleModeIndex
    disposition: DesignLintFindingDisposition
    coverage: DesignLintResolvedCoverage
    component_role_resolution: ComponentRoleResolution
    complementary_alias_resolution: ComplementaryPinFunctionAliasResolution
    candidate_results: DesignLintEvaluationCandidates
    peer_context_binding: ElectricalContractPeerContextBinding
    schematic_geometry_source: SchematicGeometryReportSource | None = None
    control_candidate_source_scan: ControlCandidateReportSourceScan | None = None
    i2c_pullup_candidate_scan: I2cPullupCandidateReportSourceScan | None = None
    power_path_candidate_source_scan: PowerPathCandidateReportSourceScan | None = None
    power_sequence_candidate_source_scan: PowerSequenceCandidateReportSourceScan | None = None
    oscillator_output_path_candidate_source_scan: (
        OscillatorOutputPathCandidateReportSourceScan | None
    ) = None
    led_current_range_candidate_source_scan: LedCurrentRangeCandidateReportSourceScan | None = None
    connector_scope_singleton_source_scan: ConnectorScopeSingletonReportSourceScan | None = None
    netlist_candidate_source_scan: NetlistCandidateReportSourceScan | None = None
    pcb_thermal_pad_scope_source_scan: PcbThermalPadScopeReportSourceScan | None = None
    schema_version: ReportSchemaVersion = CURRENT_DESIGN_LINT_REPORT_SCHEMA_VERSION
    pcb_drc_global_severity_source_scan: PcbDrcGlobalSeverityReportSourceScan | None = None
    pcb_dru_rule_report_source_scan: PcbDruRuleReportSourceScan | None = None
    pcb_drc_exclusion_report_source_scan: PcbDrcExclusionReportSourceScan | None = None
