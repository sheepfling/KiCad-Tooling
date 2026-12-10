"""Shared, dependency-light aggregate report-status precedence."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

ReportStatus = Literal["PASS", "REVIEW", "FAIL", "BLOCKED"]


@dataclass(frozen=True, slots=True)
class ReportStatusFacts:
    """Resolved status facts projected from evaluation or a persisted report."""

    blocked_evidence: bool
    open_blocking_finding: bool
    review_evidence: bool


def resolve_report_status_facts(facts: ReportStatusFacts) -> ReportStatus:
    """Apply the one aggregate precedence rule to already-classified evidence."""
    if facts.blocked_evidence:
        return "BLOCKED"
    if facts.open_blocking_finding:
        return "FAIL"
    if facts.review_evidence:
        return "REVIEW"
    return "PASS"
