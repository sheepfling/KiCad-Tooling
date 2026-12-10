"""Validate shared mapped-check receipts and dispatch rule-owned replays."""

from __future__ import annotations

from .design_lint_finding_models import DesignLintFinding
from .design_lint_mapped_topology_models import DesignLintMappedCheckRun
from .design_lint_report_status_validation import ReportSchemaVersion
from .design_lint_report_usb_data_path_validation import (
    UsbDataPathReportValidationInput,
    validate_usb_data_path_report_sources,
)
from .model_primitives import Digest


def validate_mapped_check_runs(
    runs: tuple[DesignLintMappedCheckRun, ...],
    report_netlist_sha256: Digest | None,
    findings: tuple[DesignLintFinding, ...],
    schema_version: ReportSchemaVersion,
    findings_complete: bool,
) -> None:
    """Check mapped-run identity and reconcile USB from its exact retained inputs."""
    run_ids = [item.rule_id for item in runs]
    if len(run_ids) != len(set(run_ids)):
        raise ValueError("Mapped-check execution entries must use unique rule IDs")
    for run in runs:
        validate_component_coverage_netlist_hash(
            "Mapped-check execution",
            run.status,
            run.netlist_sha256,
            report_netlist_sha256,
            required_statuses=frozenset({"EVALUATED"}),
        )
        expected_count = sum(finding.rule_id == run.rule_id for finding in findings)
        if findings_complete and run.finding_count != expected_count:
            raise ValueError("Mapped-check execution finding count must match the report findings")
    validate_usb_data_path_report_sources(
        UsbDataPathReportValidationInput(
            findings=findings,
            mapped_check_runs=runs,
            report_netlist_sha256=report_netlist_sha256,
            schema_version=schema_version,
            findings_complete=findings_complete,
        )
    )


def validate_component_coverage_netlist_hash(
    name: str,
    status: str,
    coverage_netlist_sha256: Digest | None,
    report_netlist_sha256: Digest | None,
    *,
    required_statuses: frozenset[str],
    allow_blocked_source_identity: bool = False,
) -> None:
    """Require completed coverage to retain the selected report netlist identity."""
    if allow_blocked_source_identity and status == "BLOCKED":
        return
    if coverage_netlist_sha256 is None and status not in required_statuses:
        return
    if report_netlist_sha256 is None or coverage_netlist_sha256 != report_netlist_sha256:
        raise ValueError(f"{name} coverage must use this report's native netlist")
