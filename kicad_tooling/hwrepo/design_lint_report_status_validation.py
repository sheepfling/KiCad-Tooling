"""Validate aggregate status from typed evaluation and serialized evidence."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, Literal

from .design_lint_finding_models import DesignLintFinding, DesignLintIgnore
from .design_lint_report_status_evidence import (
    DesignLintResolvedCoverage,
    DesignLintStatusEvidence,
    classify_design_lint_status_evidence,
)
from .design_lint_report_status_models import ReportStatusBasis
from .design_lint_report_status_policy import ReportStatusFacts, resolve_report_status_facts
from .model_primitives import Identifier, NonEmptyText
from .source_state_models import SourceHashInventory

ReportStatusCoverageEvidence = DesignLintResolvedCoverage

ReportStatus = Literal["PASS", "REVIEW", "FAIL", "BLOCKED"]
ReportSchemaVersion = Literal[
    "1",
    "2",
    "3",
    "4",
    "5",
    "6",
    "7",
    "8",
    "9",
    "10",
    "11",
    "12",
    "13",
    "14",
    "15",
    "16",
    "17",
    "18",
    "19",
    "20",
    "21",
    "22",
    "23",
    "24",
    "25",
    "26",
    "27",
    "28",
    "29",
    "30",
    "31",
    "32",
    "33",
    "34",
    "35",
    "36",
    "37",
    "38",
    "39",
    "40",
    "41",
    "42",
    "43",
    "44",
    "45",
    "46",
    "47",
    "48",
    "49",
    "50",
    "51",
    "52",
    "53",
    "54",
    "55",
    "56",
    "57",
    "58",
    "59",
    "60",
    "61",
    "62",
    "63",
    "64",
    "65",
    "66",
]

CURRENT_DESIGN_LINT_REPORT_SCHEMA_VERSION: Final = "60"
PRE_GLOBAL_PCB_DRC_SEVERITY_REPORT_SCHEMA_VERSION: Final = "60"
PCB_DRC_GLOBAL_SEVERITY_REPORT_SCHEMA_VERSION: Final = "63"
PCB_DRU_RULE_REPORT_SCHEMA_VERSION: Final = "64"
PCB_DRC_EXCLUSION_REPORT_SCHEMA_VERSION: Final = "65"
PCB_THERMAL_PAD_SCOPE_REPORT_SCHEMA_VERSION: Final = "66"


def report_schema_is_at_least(version: ReportSchemaVersion, minimum: int) -> bool:
    """Compare numbered report contracts without repeating version allowlists."""
    return int(version) >= minimum


@dataclass(frozen=True, slots=True)
class ReportStatusValidationInput:
    """Status evidence projected from one report without parsing issue messages."""

    schema_version: ReportSchemaVersion
    status: ReportStatus
    project_id: Identifier
    source_hashes: SourceHashInventory
    findings: tuple[DesignLintFinding, ...]
    stale_ignores: tuple[DesignLintIgnore, ...]
    status_evidence: DesignLintStatusEvidence
    status_basis: ReportStatusBasis | None
    issues: tuple[NonEmptyText, ...]


@dataclass(frozen=True, slots=True)
class ReportFindingStatusValidationInput:
    """Legacy finding dispositions and summary status retained by older reports."""

    status: ReportStatus
    findings: tuple[DesignLintFinding, ...]


def validate_report_status(inputs: ReportStatusValidationInput) -> None:
    """Validate v13-v23 aggregate status and retain the v1-v12 finding check."""
    if not report_schema_is_at_least(inputs.schema_version, 13):
        if inputs.status_basis is not None:
            raise ValueError("Typed report status basis requires schema version 13")
        validate_report_finding_status(
            ReportFindingStatusValidationInput(status=inputs.status, findings=inputs.findings)
        )
        return

    basis = inputs.status_basis
    if basis is None:
        raise ValueError("Design-lint report schema v13-v23 requires a typed status basis")
    for cause in basis.causes:
        if any(index >= len(inputs.issues) for index in cause.issue_indexes):
            raise ValueError("Report status cause references a missing display issue")
        identity_mismatch = cause.coach_project_identity_mismatch
        if (
            identity_mismatch is not None
            and identity_mismatch.requested_project_id != inputs.project_id
        ):
            raise ValueError("Coach project mismatch evidence must match the report project")
        pcb_drc_binding = cause.pcb_drc_candidate_source_binding
        if pcb_drc_binding is not None:
            if pcb_drc_binding.requested_project_id != inputs.project_id:
                raise ValueError("PCB DRC source evidence must match the report project")
            if dict(pcb_drc_binding.coach_source_hashes) != dict(inputs.source_hashes):
                raise ValueError(
                    "PCB DRC coach source inventory must match the report source hashes"
                )

    open_findings = tuple(finding for finding in inputs.findings if finding.disposition == "OPEN")
    evidence_facts = classify_design_lint_status_evidence(inputs.status_evidence)
    blocked_evidence = bool(basis.causes) or evidence_facts.blocked_evidence
    review_evidence = (
        bool(open_findings) or bool(inputs.stale_ignores) or evidence_facts.review_evidence
    )
    expected = resolve_report_status_facts(
        ReportStatusFacts(
            blocked_evidence=blocked_evidence,
            open_blocking_finding=any(finding.mode == "block" for finding in open_findings),
            review_evidence=review_evidence,
        )
    )
    if inputs.status != expected:
        raise ValueError(
            f"Design-lint report status {inputs.status} disagrees with typed evidence; "
            f"expected {expected}"
        )


def validate_report_finding_status(inputs: ReportFindingStatusValidationInput) -> None:
    """Reject legacy report statuses that understate visible open findings."""
    open_findings = tuple(finding for finding in inputs.findings if finding.disposition == "OPEN")
    has_open_blocking_finding = any(finding.mode == "block" for finding in open_findings)

    if inputs.status == "PASS" and open_findings:
        raise ValueError("PASS design-lint reports cannot retain open findings")
    if inputs.status == "REVIEW" and has_open_blocking_finding:
        raise ValueError("REVIEW design-lint reports cannot retain open blocking findings")
    if inputs.status == "FAIL" and not has_open_blocking_finding:
        raise ValueError("FAIL design-lint reports require an open blocking finding")
