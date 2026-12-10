from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from .control_input_models import ControlInputBiasHeuristicCoverage
from .crystal_network_models import CrystalNetworkCoverageReport
from .design_lint_connectivity_snapshot_models import DesignLintConnectivitySnapshot
from .design_lint_finding_models import DesignLintFinding
from .design_lint_mapped_topology_models import DesignLintMappedCheckRun
from .design_lint_report_connector_return_evidence import ConnectorReturnCoverageEvidence
from .design_lint_report_connector_scope_singleton_validation import (
    ConnectorScopeSingletonReportEvidence,
    validate_connector_scope_singleton_report_evidence_if_present,
)
from .design_lint_report_crystal_validation import validate_crystal_network_findings
from .design_lint_report_i2c_address_validation import validate_i2c_address_findings
from .design_lint_report_led_current_validation import (
    LedCurrentReportValidationInput,
    validate_led_current_report_sources,
)
from .design_lint_report_mapped_check_validation import (
    validate_component_coverage_netlist_hash as _validate_component_coverage_netlist_hash,
)
from .design_lint_report_mapped_check_validation import (
    validate_mapped_check_runs as _validate_mapped_check_runs_shared,
)
from .design_lint_report_native_evidence_models import NativeNetlistReportEvidence
from .design_lint_report_pcb_coverage_evidence import PcbCoverageEvidence
from .design_lint_report_pcb_drc_rule_coverage_evidence import PcbDrcRuleCoverageEvidence
from .design_lint_report_pcb_drc_rule_coverage_validation import (
    validate_pcb_drc_rule_coverage_findings,
)
from .design_lint_report_pcb_evidence_validation import is_source_identity_blocked
from .design_lint_report_pcb_inventory_validation import (
    validate_pcb_inventory_report_findings,
)
from .design_lint_report_pcb_measurement_validation import (
    validate_pcb_measurement_findings,
)
from .design_lint_report_pcb_rf_antenna_validation import (
    PcbRfAntennaReportValidationInput,
    validate_pcb_rf_antenna_findings,
)
from .design_lint_report_pcb_switching_loop_validation import (
    validate_pcb_switching_loop_findings,
)
from .design_lint_report_power_validation import (
    PowerReportValidationInput,
    validate_power_report_sources,
)
from .design_lint_report_protection_validation import validate_external_protection_findings
from .design_lint_report_rc_filter_validation import validate_rc_filter_findings
from .design_lint_report_return_distribution_validation import (
    validate_return_distribution_findings,
)
from .design_lint_report_signal_divider_validation import validate_signal_divider_findings
from .design_lint_report_status_validation import (
    ReportSchemaVersion,
)
from .design_lint_report_touch_pad_clearance_validation import (
    TouchPadClearanceReportValidationInput,
    validate_touch_pad_clearance_findings,
)
from .external_protection_models import (
    ExternalProtectionCoverageReport,
    external_protection_netlist_binding_issue,
)
from .i2c_address_models import I2cAddressCoverageReport
from .i2c_pullup_models import I2cPullupHeuristicCoverage
from .led_current_range_report_source_models import LedCurrentRangeCandidateReportSourceScan
from .model_primitives import Digest, Identifier, RepositoryPath
from .oscillator_output_path_report_source_models import (
    OscillatorOutputPathCandidateReportSourceScan,
)
from .power_path_report_source_models import PowerPathCandidateReportSourceScan
from .power_sequence_report_source_models import PowerSequenceCandidateReportSourceScan
from .rc_filter_models import RcFilterCoverageReport
from .regulator_feedback_models import RegulatorFeedbackCoverageReport
from .same_voltage_power_input_report_models import SameVoltagePowerInputSplitSource
from .signal_divider_models import SignalDividerCoverageReport
from .source_state_models import freeze_path_digest_inventory


@dataclass(frozen=True, slots=True)
class ProjectPolicySourceIdentity:
    """Project manifest and lint-policy files that selected this evaluation."""

    project_id: Identifier
    project_manifest_sha256: Digest
    policy_path: RepositoryPath
    policy_sha256: Digest


@dataclass(frozen=True, slots=True)
class ReportSourceIdentityEvidence:
    """Project and source identity against which report evidence is checked."""

    project_id: Identifier
    source_hashes: Mapping[RepositoryPath, Digest]
    netlist_sha256: Digest | None
    connectivity_snapshot: DesignLintConnectivitySnapshot | None
    project_policy_identity: ProjectPolicySourceIdentity | None = None
    native_netlist_evidence: NativeNetlistReportEvidence | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "source_hashes", freeze_path_digest_inventory(self.source_hashes))
        if (
            self.project_policy_identity is not None
            and self.project_policy_identity.project_id != self.project_id
        ):
            raise ValueError("Report policy identity must belong to the selected project")
        native_evidence = self.native_netlist_evidence
        if native_evidence is not None:
            if native_evidence.project_id != self.project_id:
                raise ValueError(
                    "Native netlist report evidence must belong to the selected project"
                )
            if native_evidence.artifact_identity.netlist_sha256 != self.netlist_sha256:
                raise ValueError("Native artifact netlist hash must match report source identity")

    @property
    def project_manifest_sha256(self) -> Digest | None:
        """Expose the manifest digest using the stable serialized report field."""
        identity = self.project_policy_identity
        return None if identity is None else identity.project_manifest_sha256

    @property
    def policy_path(self) -> RepositoryPath | None:
        """Expose the policy path using the stable serialized report field."""
        identity = self.project_policy_identity
        return None if identity is None else identity.policy_path

    @property
    def policy_sha256(self) -> Digest | None:
        """Expose the policy digest using the stable serialized report field."""
        identity = self.project_policy_identity
        return None if identity is None else identity.policy_sha256


@dataclass(frozen=True, slots=True)
class ReportFindingContext:
    """Reported findings, report schema, and whether their collection is complete."""

    findings: tuple[DesignLintFinding, ...]
    complete: bool
    schema_version: ReportSchemaVersion = "36"


@dataclass(frozen=True, slots=True)
class NetlistCoverageEvidence:
    """Coverage reports whose identity and finding counts bind to one netlist."""

    i2c_address: I2cAddressCoverageReport
    external_protection: ExternalProtectionCoverageReport
    crystal_network: CrystalNetworkCoverageReport
    regulator_feedback: RegulatorFeedbackCoverageReport
    signal_divider: SignalDividerCoverageReport
    rc_filter: RcFilterCoverageReport


@dataclass(frozen=True, slots=True)
class HeuristicCoverageEvidence:
    """Netlist-bound control-input and I2C pull-up heuristic reports."""

    control_input_bias: ControlInputBiasHeuristicCoverage
    i2c_pullup: I2cPullupHeuristicCoverage


@dataclass(frozen=True, slots=True)
class SourceBoundEvidenceValidationInput:
    """Domain-owned evidence routes entering published report validation."""

    source_identity: ReportSourceIdentityEvidence
    finding_context: ReportFindingContext
    netlist_coverage: NetlistCoverageEvidence
    connector_return: ConnectorReturnCoverageEvidence
    pcb_coverage: PcbCoverageEvidence
    pcb_drc_rule_coverage: PcbDrcRuleCoverageEvidence
    heuristic_coverage: HeuristicCoverageEvidence
    mapped_check_runs: tuple[DesignLintMappedCheckRun, ...]
    component_map_identity_required: bool
    external_protection_map_identity_required: bool
    include_i2c_unmapped_findings: bool = False
    require_i2c_unmapped_scan: bool = False
    same_voltage_power_input_sources: tuple[SameVoltagePowerInputSplitSource, ...] | None = None
    power_path_candidate_source_scan: PowerPathCandidateReportSourceScan | None = None
    power_sequence_candidate_source_scan: PowerSequenceCandidateReportSourceScan | None = None
    oscillator_source_scan: OscillatorOutputPathCandidateReportSourceScan | None = None
    led_current_source_scan: LedCurrentRangeCandidateReportSourceScan | None = None
    connector_scope_singleton: ConnectorScopeSingletonReportEvidence | None = None


def validate_source_bound_evidence(inputs: SourceBoundEvidenceValidationInput) -> None:
    """Dispatch the report's source-bound evidence to typed scope validators."""
    _validate_authored_map_identity(
        inputs.netlist_coverage,
        inputs.connector_return,
        component_map_identity_required=inputs.component_map_identity_required,
        external_protection_map_identity_required=inputs.external_protection_map_identity_required,
    )
    _validate_external_protection_coverage(
        inputs.netlist_coverage.external_protection,
        inputs.source_identity.netlist_sha256,
        inputs.finding_context,
    )
    _validate_netlist_and_connector_coverage(
        inputs.netlist_coverage,
        inputs.connector_return,
        inputs.source_identity.netlist_sha256,
        inputs.finding_context,
        include_i2c_unmapped_findings=inputs.include_i2c_unmapped_findings,
        require_i2c_unmapped_scan=inputs.require_i2c_unmapped_scan,
    )
    _validate_connectivity_snapshot(inputs.source_identity)
    validate_connector_scope_singleton_report_evidence_if_present(inputs)
    _validate_pcb_inventory_coverage(
        inputs.pcb_coverage,
        inputs.source_identity.netlist_sha256,
        inputs.finding_context,
    )
    _validate_heuristic_coverage(inputs.heuristic_coverage, inputs.source_identity.netlist_sha256)
    _validate_pcb_measurement_coverage(
        inputs.pcb_coverage,
        inputs.source_identity.netlist_sha256,
        inputs.finding_context,
    )
    validate_pcb_drc_rule_coverage_findings(
        findings=inputs.finding_context.findings,
        complete=inputs.finding_context.complete,
        schema_version=inputs.finding_context.schema_version,
        coverage=inputs.pcb_drc_rule_coverage,
    )
    _validate_mapped_check_runs(
        inputs.mapped_check_runs,
        inputs.source_identity.netlist_sha256,
        inputs.finding_context,
    )
    validate_power_report_sources(
        PowerReportValidationInput(
            findings=inputs.finding_context.findings,
            mapped_check_runs=inputs.mapped_check_runs,
            report_netlist_sha256=inputs.source_identity.netlist_sha256,
            schema_version=inputs.finding_context.schema_version,
            findings_complete=inputs.finding_context.complete,
            same_voltage_source_rows=inputs.same_voltage_power_input_sources,
            regulator_feedback=inputs.netlist_coverage.regulator_feedback,
            power_path_source_scan=inputs.power_path_candidate_source_scan,
            power_sequence_source_scan=inputs.power_sequence_candidate_source_scan,
            oscillator_source_scan=inputs.oscillator_source_scan,
        )
    )
    validate_led_current_report_sources(
        LedCurrentReportValidationInput(
            findings=inputs.finding_context.findings,
            source_scan=inputs.led_current_source_scan,
            mapped_check_runs=inputs.mapped_check_runs,
            report_netlist_sha256=inputs.source_identity.netlist_sha256,
            schema_version=inputs.finding_context.schema_version,
            findings_complete=inputs.finding_context.complete,
        )
    )


def _validate_authored_map_identity(
    netlist_coverage: NetlistCoverageEvidence,
    connector_return: ConnectorReturnCoverageEvidence,
    *,
    component_map_identity_required: bool,
    external_protection_map_identity_required: bool,
) -> None:
    if component_map_identity_required:
        for name, coverage in (
            ("I2C address", netlist_coverage.i2c_address),
            ("Crystal network", netlist_coverage.crystal_network),
            ("Regulator feedback", netlist_coverage.regulator_feedback),
            ("Signal divider", netlist_coverage.signal_divider),
            ("RC filter", netlist_coverage.rc_filter),
            ("Connector return-distribution", connector_return.distribution),
        ):
            if coverage.status in {"COMPLETE", "INCOMPLETE"} and coverage.map_sha256 is None:
                raise ValueError(f"{name} coverage must bind its authored map hash in schema 10")
    protection = netlist_coverage.external_protection
    if (
        external_protection_map_identity_required
        and protection.status in {"COMPLETE", "INCOMPLETE", "UNDECLARED"}
        and protection.authored_map_configured is None
    ):
        raise ValueError(
            "External-protection coverage must record whether an authored map was configured "
            "in schema 11"
        )


def _validate_external_protection_coverage(
    coverage: ExternalProtectionCoverageReport,
    report_netlist_sha256: Digest | None,
    finding_context: ReportFindingContext,
) -> None:
    issue = external_protection_netlist_binding_issue(coverage, report_netlist_sha256)
    if issue is not None:
        raise ValueError(issue)
    validate_external_protection_findings(
        coverage,
        finding_context.findings,
        complete=finding_context.complete,
    )


def _validate_netlist_and_connector_coverage(
    netlist_coverage: NetlistCoverageEvidence,
    connector_return: ConnectorReturnCoverageEvidence,
    report_netlist_sha256: Digest | None,
    finding_context: ReportFindingContext,
    *,
    include_i2c_unmapped_findings: bool,
    require_i2c_unmapped_scan: bool,
) -> None:
    named_coverage = (
        ("I2C address", netlist_coverage.i2c_address),
        ("Crystal network", netlist_coverage.crystal_network),
        ("Regulator feedback", netlist_coverage.regulator_feedback),
        ("Signal divider", netlist_coverage.signal_divider),
        ("RC filter", netlist_coverage.rc_filter),
        ("Connector return-distribution", connector_return.distribution),
    )
    for name, coverage in named_coverage:
        _validate_component_coverage_netlist_hash(
            name,
            coverage.status,
            coverage.netlist_sha256,
            report_netlist_sha256,
            required_statuses=frozenset({"COMPLETE", "INCOMPLETE"}),
            allow_blocked_source_identity=True,
        )
    validate_i2c_address_findings(
        netlist_coverage.i2c_address,
        finding_context.findings,
        complete=finding_context.complete,
        include_unmapped=include_i2c_unmapped_findings,
        require_complete_unmapped_scan=require_i2c_unmapped_scan,
    )
    validate_signal_divider_findings(
        netlist_coverage.signal_divider,
        finding_context.findings,
        complete=finding_context.complete,
        schema_version=finding_context.schema_version,
    )
    validate_rc_filter_findings(
        netlist_coverage.rc_filter,
        finding_context.findings,
        complete=finding_context.complete,
        schema_version=finding_context.schema_version,
    )
    validate_crystal_network_findings(
        netlist_coverage.crystal_network,
        finding_context.findings,
        complete=finding_context.complete,
        schema_version=finding_context.schema_version,
    )
    distribution = connector_return.distribution
    if distribution.status in {"COMPLETE", "INCOMPLETE"} and (
        connector_return.interface_catalog_sha256 is None
        or distribution.interface_catalog_sha256 != connector_return.interface_catalog_sha256
    ):
        raise ValueError(
            "Connector return-distribution coverage must use this report's interface catalog"
        )
    validate_return_distribution_findings(
        distribution,
        finding_context.findings,
        complete=finding_context.complete,
    )


def _validate_connectivity_snapshot(source: ReportSourceIdentityEvidence) -> None:
    snapshot = source.connectivity_snapshot
    if snapshot is not None and (
        snapshot.project_id != source.project_id
        or dict(snapshot.source_hashes) != dict(source.source_hashes)
        or snapshot.netlist_sha256 != source.netlist_sha256
    ):
        raise ValueError("Connectivity snapshot must use this report's source-bound netlist")


def _validate_pcb_inventory_coverage(
    coverage: PcbCoverageEvidence,
    report_netlist_sha256: Digest | None,
    finding_context: ReportFindingContext,
) -> None:
    inventory = coverage.component_inventory
    _validate_component_coverage_netlist_hash(
        "PCB component inventory",
        inventory.status,
        inventory.netlist_sha256,
        report_netlist_sha256,
        required_statuses=frozenset({"COMPLETE"}),
        allow_blocked_source_identity=is_source_identity_blocked(inventory),
    )
    validate_pcb_inventory_report_findings(
        inventory,
        finding_context.findings,
        complete=finding_context.complete,
        schema_version=finding_context.schema_version,
    )


def _validate_heuristic_coverage(
    coverage: HeuristicCoverageEvidence,
    report_netlist_sha256: Digest | None,
) -> None:
    for name, item in (
        ("Control-input bias", coverage.control_input_bias),
        ("I2C pull-up", coverage.i2c_pullup),
    ):
        _validate_component_coverage_netlist_hash(
            name,
            item.status,
            item.netlist_sha256,
            report_netlist_sha256,
            required_statuses=frozenset({"COMPLETE", "OPEN"}),
            allow_blocked_source_identity=True,
        )


def _validate_pcb_measurement_coverage(
    coverage: PcbCoverageEvidence,
    report_netlist_sha256: Digest | None,
    finding_context: ReportFindingContext,
) -> None:
    _validate_component_coverage_netlist_hash(
        "RF module antenna",
        coverage.rf_module_antenna.status,
        coverage.rf_module_antenna.netlist_sha256,
        report_netlist_sha256,
        required_statuses=frozenset({"COMPLETE", "INCOMPLETE"}),
    )
    _validate_component_coverage_netlist_hash(
        "Touch-pad clearance",
        coverage.touch_pad_clearance.status,
        coverage.touch_pad_clearance.netlist_sha256,
        report_netlist_sha256,
        required_statuses=frozenset({"COMPLETE", "INCOMPLETE"}),
    )
    validate_pcb_rf_antenna_findings(
        PcbRfAntennaReportValidationInput(
            coverage=coverage.rf_module_antenna,
            findings=finding_context.findings,
            complete=finding_context.complete,
            schema_version=finding_context.schema_version,
        )
    )
    touch_clearance = coverage.touch_pad_clearance
    validate_touch_pad_clearance_findings(
        TouchPadClearanceReportValidationInput(
            coverage=touch_clearance,
            findings=finding_context.findings,
            complete=finding_context.complete,
        )
    )
    validate_pcb_measurement_findings(
        findings=finding_context.findings,
        complete=finding_context.complete,
        schema_version=finding_context.schema_version,
        pcb_decoupling=coverage.decoupling,
        pcb_protection_path=coverage.protection_path,
        pcb_track_width=coverage.track_width,
        pcb_reference_plane=coverage.reference_plane,
        pcb_thermal_via=coverage.thermal_via,
    )
    validate_pcb_switching_loop_findings(
        findings=finding_context.findings,
        complete=finding_context.complete,
        schema_version=finding_context.schema_version,
        pcb_switching_loop=coverage.switching_loop,
    )


def _validate_mapped_check_runs(
    runs: tuple[DesignLintMappedCheckRun, ...],
    report_netlist_sha256: Digest | None,
    finding_context: ReportFindingContext,
) -> None:
    _validate_mapped_check_runs_shared(
        runs,
        report_netlist_sha256,
        finding_context.findings,
        finding_context.schema_version,
        finding_context.complete,
    )
