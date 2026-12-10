"""Resolve the full report status from staged typed evaluation evidence."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .bus_signal_pairs import ComplementaryPinFunctionAliasResolution
from .component_roles import ComponentRoleResolution
from .design_lint_evaluation_types import (
    DesignLintEvaluationCandidates,
    DesignLintFindingDisposition,
)
from .design_lint_report_status_evidence import (
    DesignLintResolvedCoverage,
    DesignLintStatusEvidence,
    classify_design_lint_status_evidence,
)
from .design_lint_report_status_policy import ReportStatusFacts, resolve_report_status_facts
from .electrical_contract_peer_context_binding import ElectricalContractPeerContextBinding


@dataclass(frozen=True, slots=True)
class ReportStatusResolutionInput:
    """Typed evidence groups that determine the aggregate report status."""

    disposition: DesignLintFindingDisposition
    coverage: DesignLintResolvedCoverage
    candidate_results: DesignLintEvaluationCandidates
    component_role_resolution: ComponentRoleResolution
    complementary_alias_resolution: ComplementaryPinFunctionAliasResolution
    peer_context_binding: ElectricalContractPeerContextBinding


def resolve_design_lint_report_status(
    inputs: ReportStatusResolutionInput,
) -> Literal["PASS", "REVIEW", "FAIL", "BLOCKED"]:
    """Apply report-status precedence once to the fully resolved evidence groups."""
    coverage = inputs.coverage
    candidates = inputs.candidate_results
    open_findings = tuple(
        finding for finding in inputs.disposition.findings if finding.disposition == "OPEN"
    )
    status_evidence = classify_design_lint_status_evidence(
        DesignLintStatusEvidence(
            coverage=coverage,
            connector_peer_pin_coverage=candidates.connector_peer_pin_coverage,
            mapped_check_runs=candidates.mapped_check_runs,
        )
    )
    has_blocked_evidence = (
        status_evidence.blocked_evidence
        or bool(inputs.peer_context_binding.issues)
        or bool(inputs.component_role_resolution.issues)
        or bool(inputs.complementary_alias_resolution.issues)
    )
    has_incomplete_or_review_evidence = (
        status_evidence.review_evidence
        or bool(open_findings)
        or bool(inputs.disposition.stale_ignores)
    )
    return resolve_report_status_facts(
        ReportStatusFacts(
            blocked_evidence=has_blocked_evidence,
            open_blocking_finding=any(finding.mode == "block" for finding in open_findings),
            review_evidence=has_incomplete_or_review_evidence,
        )
    )
