"""Apply project rule modes and exact-fingerprint ignores to lint findings."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal

from .design_lint_candidate_aggregation import fingerprint
from .design_lint_evaluation_types import (
    DesignLintEvaluationCandidates,
    DesignLintEvaluationPreparation,
    DesignLintFindingDisposition,
)
from .design_lint_finding_models import DesignLintFinding, DesignLintIgnore, DesignLintRuleOverride
from .design_lint_ignore_expiry import decision_expired
from .design_lint_types import Candidate


def resolve_finding_dispositions(
    prepared: DesignLintEvaluationPreparation,
    candidate_results: DesignLintEvaluationCandidates,
) -> DesignLintFindingDisposition:
    """Apply reviewed modes and ignores without changing candidate evidence."""
    return resolve_candidate_dispositions(
        candidate_results.items,
        {str(key): value for key, value in prepared.default_modes.items()},
        prepared.overrides,
        prepared.ignores,
        prepared.request.policy.review_date,
    )


def resolve_candidate_dispositions(
    items: tuple[Candidate, ...],
    default_modes: Mapping[str, Literal["review", "block", "off"]],
    overrides: Mapping[str, DesignLintRuleOverride],
    ignores: Mapping[str, DesignLintIgnore],
    review_date: str | None,
) -> DesignLintFindingDisposition:
    """Resolve policy for candidates from any source-bound inspection lane."""
    findings: list[DesignLintFinding] = []
    seen: set[str] = set()
    for item in items:
        key = fingerprint(item)
        if key in seen:
            return DesignLintFindingDisposition(
                seen=frozenset(seen),
                findings=tuple(findings),
                issue=f"Multiple candidates share fingerprint {key} for rule {item.rule_id}",
            )
        seen.add(key)
        override = overrides.get(item.rule_id)
        if override is not None and decision_expired(override, review_date):
            override = None
        mode: Literal["review", "block", "off"] = (
            default_modes[item.rule_id] if override is None else override.mode
        )
        ignored = ignores.get(key)
        if ignored is not None and ignored.rule_id != item.rule_id:
            return DesignLintFindingDisposition(
                seen=frozenset(seen),
                findings=tuple(findings),
                issue=f"Ignore {key} names the wrong rule",
            )
        if ignored is not None and decision_expired(ignored, review_date):
            ignored = None
        disposition: Literal["OPEN", "IGNORED", "RULE_OFF"] = (
            "RULE_OFF" if mode == "off" else "IGNORED" if ignored is not None else "OPEN"
        )
        findings.append(
            DesignLintFinding(
                rule_id=item.rule_id,
                fingerprint=key,
                subject=item.subject,
                message=item.message,
                evidence=item.evidence,
                mode=mode,
                disposition=disposition,
                reason=(
                    override.reason
                    if disposition == "RULE_OFF" and override is not None
                    else ignored.reason
                    if disposition == "IGNORED" and ignored is not None
                    else None
                ),
            )
        )
    return DesignLintFindingDisposition(seen=frozenset(seen), findings=tuple(findings))
