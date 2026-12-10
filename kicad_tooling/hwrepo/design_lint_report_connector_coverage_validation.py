from __future__ import annotations

from dataclasses import dataclass

from .connector_coverage_models import ConnectorCoverageReport
from .connector_peer_pin_models import ConnectorPeerPinHeuristicCoverage
from .design_lint_finding_models import DesignLintFinding
from .design_lint_report_connector_part_id_peer_validation import (
    validate_connector_part_id_peer_coverage_sources,
)
from .design_lint_report_connector_peer_pin_validation import (
    validate_connector_footprint_named_all_open_findings,
    validate_connector_footprint_named_divergence_findings,
    validate_connector_footprint_named_open_outlier_findings,
    validate_connector_footprint_passive_return_findings,
    validate_connector_footprint_peer_pin_findings,
    validate_connector_generic_all_open_findings,
    validate_connector_numeric_peer_open_findings,
    validate_connector_peer_pin_assignment_outlier_findings,
    validate_connector_peer_pin_divergence_findings,
    validate_connector_repeated_pin_findings,
)
from .design_lint_report_status_validation import ReportSchemaVersion, report_schema_is_at_least
from .model_primitives import Digest


@dataclass(frozen=True, slots=True)
class ConnectorCoverageSourceValidationInput:
    """Connector source identity and report identity entering aggregate validation."""

    netlist_sha256: Digest | None
    connector_coverage: ConnectorCoverageReport | None
    project_manifest_sha256: Digest | None
    require_project_manifest_identity: bool


def validate_report_connector_coverage_source(
    *,
    netlist_sha256: Digest | None,
    connector_coverage: ConnectorCoverageReport | None,
    project_manifest_sha256: Digest | None,
    schema_version: ReportSchemaVersion,
) -> None:
    """Derive connector source-identity requirements from one report schema."""
    coverage_has_manifest_identity = (
        connector_coverage is not None and connector_coverage.project_manifest_sha256 is not None
    )
    validate_connector_coverage_source(
        ConnectorCoverageSourceValidationInput(
            netlist_sha256=netlist_sha256,
            connector_coverage=connector_coverage,
            project_manifest_sha256=project_manifest_sha256,
            require_project_manifest_identity=(
                report_schema_is_at_least(schema_version, 12)
                and (project_manifest_sha256 is not None or coverage_has_manifest_identity)
            ),
        )
    )


def validate_connector_coverage_source(inputs: ConnectorCoverageSourceValidationInput) -> None:
    """Bind connector coverage to the native netlist and, when available, its review source."""
    netlist_sha256 = inputs.netlist_sha256
    connector_coverage = inputs.connector_coverage
    if connector_coverage is None:
        return
    if connector_coverage.status != "BLOCKED":
        if connector_coverage.netlist_sha256 != netlist_sha256:
            raise ValueError("Connector coverage must be bound to this report's native netlist")
        if connector_coverage.uses_interface_catalog and (
            connector_coverage.interface_catalog_path is None
            or connector_coverage.interface_catalog_sha256 is None
        ):
            raise ValueError(
                "Connector coverage using an interface catalog must retain its source path and digest"
            )
    if inputs.require_project_manifest_identity:
        if inputs.project_manifest_sha256 is None:
            raise ValueError("Source-bound connector coverage requires a project manifest digest")
        if connector_coverage.project_manifest_sha256 != inputs.project_manifest_sha256:
            raise ValueError("Connector coverage must match this report's project manifest")


def validate_connector_peer_pin_coverage(
    *,
    netlist_sha256: Digest | None,
    findings: tuple[DesignLintFinding, ...],
    findings_complete: bool,
    connector_peer_pin_coverage: ConnectorPeerPinHeuristicCoverage | None,
    require_all_open_source_rows: bool = False,
    require_assignment_outlier_source_rows: bool = False,
    require_numeric_open_source_rows: bool = False,
    require_repeated_function_source_rows: bool = False,
    require_passive_return_source_rows: bool = False,
    require_named_divergence_source_rows: bool = False,
    require_named_all_open_source_rows: bool = False,
    require_peer_pin_divergence_source_rows: bool = False,
    require_footprint_peer_pin_source_rows: bool = False,
    require_footprint_peer_open_outlier_source_rows: bool = False,
    require_named_footprint_open_outlier_source_rows: bool = False,
    schema_version: ReportSchemaVersion = "49",
) -> None:
    validate_connector_part_id_peer_coverage_sources(
        coverage=connector_peer_pin_coverage,
        netlist_sha256=netlist_sha256,
        findings=findings,
        require_source_rows=report_schema_is_at_least(schema_version, 50),
    )
    validate_connector_footprint_peer_pin_findings(
        coverage=(
            None
            if connector_peer_pin_coverage is None
            else connector_peer_pin_coverage.footprint_alias_coverage
        ),
        findings=findings,
        complete=findings_complete,
        require_source_rows=require_footprint_peer_pin_source_rows,
        require_open_outlier_source_rows=require_footprint_peer_open_outlier_source_rows,
    )
    validate_connector_footprint_named_open_outlier_findings(
        coverage=(
            None
            if connector_peer_pin_coverage is None
            else connector_peer_pin_coverage.footprint_alias_coverage
        ),
        findings=findings,
        complete=findings_complete,
        require_source_rows=require_named_footprint_open_outlier_source_rows,
    )
    validate_connector_peer_pin_divergence_findings(
        coverage=connector_peer_pin_coverage,
        findings=findings,
        complete=findings_complete,
        require_source_rows=require_peer_pin_divergence_source_rows,
    )
    validate_connector_generic_all_open_findings(
        coverage=connector_peer_pin_coverage,
        findings=findings,
        netlist_sha256=netlist_sha256,
        complete=findings_complete,
        require_source_rows=require_all_open_source_rows,
    )
    validate_connector_peer_pin_assignment_outlier_findings(
        coverage=connector_peer_pin_coverage,
        findings=findings,
        netlist_sha256=netlist_sha256,
        complete=findings_complete,
        require_source_rows=require_assignment_outlier_source_rows,
    )
    validate_connector_numeric_peer_open_findings(
        coverage=connector_peer_pin_coverage,
        findings=findings,
        netlist_sha256=netlist_sha256,
        complete=findings_complete,
        require_source_rows=require_numeric_open_source_rows,
    )
    validate_connector_footprint_passive_return_findings(
        coverage=connector_peer_pin_coverage,
        findings=findings,
        complete=findings_complete,
        require_source_rows=require_passive_return_source_rows,
    )
    validate_connector_footprint_named_divergence_findings(
        coverage=connector_peer_pin_coverage,
        findings=findings,
        complete=findings_complete,
        require_source_rows=require_named_divergence_source_rows,
    )
    validate_connector_footprint_named_all_open_findings(
        coverage=connector_peer_pin_coverage,
        findings=findings,
        complete=findings_complete,
        require_source_rows=require_named_all_open_source_rows,
    )
    if connector_peer_pin_coverage is not None:
        item = connector_peer_pin_coverage
        if item.netlist_sha256 != netlist_sha256:
            raise ValueError("Connector peer-pin coverage must use this report's native netlist")
        validate_connector_repeated_pin_findings(
            coverage=item,
            findings=findings,
            complete=findings_complete,
            require_source_rows=require_repeated_function_source_rows,
        )
        if not findings_complete:
            return
        expected_counts = (
            (
                "connector.peer_pin_assignment_outlier",
                item.peer_pin_outlier_finding_count,
            ),
            (
                "connector.peer_pin_assignment_divergence",
                item.peer_pin_divergence_finding_count,
            ),
            (
                "connector.generic_peer_pin_all_open",
                item.generic_peer_pin_all_open_finding_count,
            ),
            (
                "connector.generic_peer_pin_open_outlier",
                item.generic_peer_pin_open_outlier_finding_count,
            ),
            (
                "connector.footprint_named_signal_assignment_divergence",
                item.footprint_alias_coverage.named_signal_divergence_finding_count,
            ),
        )
        for rule_id, expected_count in expected_counts:
            actual_count = sum(finding.rule_id == rule_id for finding in findings)
            if actual_count != expected_count:
                raise ValueError(f"Connector peer-pin coverage count must match {rule_id} findings")
        passive_divergence_rule_ids = {
            "connector.footprint_named_passive_assignment_divergence",
            "connector.footprint_passive_supply_assignment_divergence",
        }
        passive_divergence_count = sum(
            finding.rule_id in passive_divergence_rule_ids for finding in findings
        )
        if (
            passive_divergence_count
            != item.footprint_alias_coverage.named_passive_divergence_finding_count
        ):
            raise ValueError("Connector peer-pin passive divergence coverage must match findings")
        footprint_findings = sum(
            finding.rule_id == "connector.footprint_peer_pin_assignment_divergence"
            for finding in findings
        )
        if footprint_findings != item.footprint_alias_coverage.divergence_finding_count:
            raise ValueError("Connector footprint-alias peer coverage count must match findings")
        named_power_input_divergence_findings = sum(
            finding.rule_id == "connector.footprint_named_power_input_assignment_divergence"
            for finding in findings
        )
        if (
            named_power_input_divergence_findings
            != item.footprint_alias_coverage.named_power_input_divergence_finding_count
        ):
            raise ValueError("Named power-input footprint-alias coverage count must match findings")
        named_power_input_all_open_findings = sum(
            finding.rule_id == "connector.footprint_named_power_input_all_open"
            for finding in findings
        )
        if (
            named_power_input_all_open_findings
            != item.footprint_alias_coverage.named_power_input_all_open_finding_count
        ):
            raise ValueError(
                "Named power-input all-open footprint-alias coverage count must match findings"
            )
        passive_supply_all_open_findings = sum(
            finding.rule_id == "connector.footprint_passive_supply_all_open" for finding in findings
        )
        if (
            passive_supply_all_open_findings
            != item.footprint_alias_coverage.passive_supply_all_open_finding_count
        ):
            raise ValueError(
                "Passive-supply all-open footprint-alias coverage count must match findings"
            )
        named_power_output_all_open_findings = sum(
            finding.rule_id == "connector.footprint_named_power_output_all_open"
            for finding in findings
        )
        if (
            named_power_output_all_open_findings
            != item.footprint_alias_coverage.named_power_output_all_open_finding_count
        ):
            raise ValueError(
                "Named power-output all-open footprint-alias coverage count must match findings"
            )
        named_signal_all_open_findings = sum(
            finding.rule_id == "connector.footprint_named_signal_all_open" for finding in findings
        )
        if (
            named_signal_all_open_findings
            != item.footprint_alias_coverage.named_signal_all_open_finding_count
        ):
            raise ValueError(
                "Named signal all-open footprint-alias coverage count must match findings"
            )
        named_power_output_divergence_findings = sum(
            finding.rule_id == "connector.footprint_named_power_output_assignment_divergence"
            for finding in findings
        )
        if (
            named_power_output_divergence_findings
            != item.footprint_alias_coverage.named_power_output_divergence_finding_count
        ):
            raise ValueError(
                "Named power-output footprint-alias coverage count must match findings"
            )
        footprint_open_findings = sum(
            finding.rule_id
            in {
                "connector.footprint_peer_pin_open_outlier",
                "connector.footprint_named_power_input_open_outlier",
                "connector.footprint_named_signal_input_open_outlier",
                "connector.footprint_named_power_output_open_outlier",
                "connector.footprint_named_signal_output_open_outlier",
                "connector.footprint_named_signal_mode_dependent_open_outlier",
                "connector.footprint_named_passive_open_outlier",
                "connector.footprint_passive_supply_open_outlier",
            }
            for finding in findings
        )
        if footprint_open_findings != item.footprint_alias_coverage.open_outlier_finding_count:
            raise ValueError(
                "Connector footprint-alias open-peer coverage count must match findings"
            )
        footprint_all_open_findings = sum(
            finding.rule_id == "connector.footprint_peer_pin_all_open" for finding in findings
        )
        if footprint_all_open_findings != item.footprint_alias_coverage.all_open_finding_count:
            raise ValueError(
                "Connector footprint-alias all-open coverage count must match findings"
            )
        part_id_expected_counts = (
            (
                "connector.peer_pin_assignment_outlier",
                item.part_id_alias_coverage.outlier_finding_count,
            ),
            (
                "connector.peer_pin_assignment_divergence",
                item.part_id_alias_coverage.divergence_finding_count,
            ),
        )
        for rule_id, expected_count in part_id_expected_counts:
            actual_count = sum(
                finding.rule_id == rule_id
                and finding.evidence.get("peer_identity_basis") == ("part_id",)
                for finding in findings
            )
            if actual_count != expected_count:
                raise ValueError(
                    f"Connector PART_ID peer coverage count must match {rule_id} findings"
                )
