"""Shared one-to-one reconciliation for retained lint candidates and findings."""

from __future__ import annotations

from collections.abc import Collection, Iterable

from .design_lint_finding_identity import candidate_fingerprint
from .design_lint_finding_models import DesignLintFinding
from .design_lint_types import Candidate
from .model_primitives import Digest, NonEmptyText


def validate_report_candidate_projection(
    findings: tuple[DesignLintFinding, ...],
    candidates: Iterable[Candidate],
    rule_ids: Collection[str],
    mismatch_message: NonEmptyText,
) -> None:
    """Require each finding in the selected families to equal one exact candidate."""
    expected_by_fingerprint: dict[Digest, Candidate] = {}
    for candidate in candidates:
        if candidate.rule_id not in rule_ids:
            raise ValueError(mismatch_message)
        fingerprint = candidate_fingerprint(candidate)
        if fingerprint in expected_by_fingerprint:
            raise ValueError(mismatch_message)
        expected_by_fingerprint[fingerprint] = candidate

    actual = tuple(finding for finding in findings if finding.rule_id in rule_ids)
    if len(actual) != len(expected_by_fingerprint):
        raise ValueError(mismatch_message)

    unmatched = dict(expected_by_fingerprint)
    for finding in actual:
        candidate = unmatched.pop(finding.fingerprint, None)
        if (
            candidate is None
            or finding.rule_id != candidate.rule_id
            or finding.subject != candidate.subject
            or finding.message != candidate.message
            or finding.evidence != candidate.evidence
        ):
            raise ValueError(mismatch_message)
    if unmatched:
        raise ValueError(mismatch_message)
