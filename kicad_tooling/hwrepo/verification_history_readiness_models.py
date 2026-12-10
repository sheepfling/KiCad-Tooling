"""Readiness receipt records and comparison rules for verification history."""

from __future__ import annotations

from typing import Literal

from pydantic import model_validator

from .comparison_change_models import Change
from .model_primitives import Digest, Identifier, RepositoryPath, StrictModel
from .verification_history_types import EvidenceState, ReadinessComparisonKey, ReadinessStatus


class HistoryReadiness(StrictModel):
    receipt: RepositoryPath | None = None
    receipt_sha256: Digest | None = None
    release_id: Identifier | None = None
    checked_on: str | None = None
    source_stable: bool | None = None
    artifact_enumeration_complete: bool | None = None
    evidence_references_match: bool | None = None
    report_artifact_digests_match: bool | None = None
    status: ReadinessStatus = "NOT_SELECTED"
    integrity: EvidenceState = "NOT_SELECTED"
    issue_codes: tuple[str, ...] = ()
    issues: tuple[str, ...] = ()

    @property
    def comparison_key(self) -> ReadinessComparisonKey:
        """Return the fields that define a readiness summary change."""
        return (
            self.status,
            self.issue_codes,
            self.integrity,
            self.source_stable,
            self.artifact_enumeration_complete,
            self.evidence_references_match,
            self.report_artifact_digests_match,
        )


ReadinessIssueCodeComparisonBlocker = Literal[
    "RECEIPT_NOT_SELECTED",
    "RECEIPT_NOT_CURRENT",
    "CHECKS_NOT_RECORDED",
    "CHECKS_NOT_SUCCESSFUL",
]

READINESS_ISSUE_CODE_COMPARISON_BLOCKER_MESSAGES: tuple[
    tuple[ReadinessIssueCodeComparisonBlocker, str], ...
] = (
    ("RECEIPT_NOT_SELECTED", "a readiness receipt is not selected"),
    ("RECEIPT_NOT_CURRENT", "a selected readiness receipt is not current"),
    ("CHECKS_NOT_RECORDED", "one or more evidence checks were not recorded"),
    ("CHECKS_NOT_SUCCESSFUL", "one or more evidence checks were unsuccessful"),
)


def readiness_issue_code_comparison_blocker_message(
    blocker: ReadinessIssueCodeComparisonBlocker,
) -> str:
    """Return a stable human explanation for one comparison blocker."""
    return next(
        message
        for key, message in READINESS_ISSUE_CODE_COMPARISON_BLOCKER_MESSAGES
        if key == blocker
    )


def readiness_check_values(
    readiness: HistoryReadiness,
) -> tuple[tuple[str, bool | None], ...]:
    """Return the captured readiness checks with their display labels."""
    return (
        ("source stability", readiness.source_stable),
        ("artifact enumeration complete", readiness.artifact_enumeration_complete),
        ("evidence references match", readiness.evidence_references_match),
        ("report artifact digests match", readiness.report_artifact_digests_match),
    )


def readiness_issue_code_comparison_blockers(
    before: HistoryReadiness,
    after: HistoryReadiness,
) -> tuple[ReadinessIssueCodeComparisonBlocker, ...]:
    """Return why retained readiness receipts cannot support issue-code deltas."""
    blockers: list[ReadinessIssueCodeComparisonBlocker] = []
    receipts = (before, after)
    if any(item.receipt is None or item.integrity == "NOT_SELECTED" for item in receipts):
        blockers.append("RECEIPT_NOT_SELECTED")
    elif any(item.integrity != "CURRENT" for item in receipts):
        blockers.append("RECEIPT_NOT_CURRENT")

    values = tuple(value for item in receipts for _, value in readiness_check_values(item))
    if any(value is None for value in values):
        blockers.append("CHECKS_NOT_RECORDED")
    if any(value is False for value in values):
        blockers.append("CHECKS_NOT_SUCCESSFUL")
    return tuple(blockers)


def readiness_issue_code_comparison_available(
    before: HistoryReadiness,
    after: HistoryReadiness,
) -> bool:
    """Issue-code deltas require selected current receipts with successful checks."""
    return not readiness_issue_code_comparison_blockers(before, after)


class HistoryReadinessChange(StrictModel):
    change: Change
    before: HistoryReadiness
    after: HistoryReadiness
    comparison_available: bool = False
    added_issue_codes: tuple[str, ...] = ()
    removed_issue_codes: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_issue_code_comparison(self) -> HistoryReadinessChange:
        if not self.comparison_available:
            if self.added_issue_codes or self.removed_issue_codes:
                raise ValueError("Readiness issue-code deltas require an available comparison")
            return self
        if not readiness_issue_code_comparison_available(self.before, self.after):
            raise ValueError(
                "Readiness issue-code comparison requires two current receipts with all "
                "evidence checks recorded as successful"
            )
        expected_added = tuple(sorted(set(self.after.issue_codes) - set(self.before.issue_codes)))
        expected_removed = tuple(sorted(set(self.before.issue_codes) - set(self.after.issue_codes)))
        if self.added_issue_codes != expected_added or self.removed_issue_codes != expected_removed:
            raise ValueError("Readiness issue-code deltas must match the retained receipts")
        return self
