"""Apply project rule modes and exact-fingerprint ignores to lint findings."""

from __future__ import annotations

from typing import Literal

from .design_lint_evaluation_types import (
    DesignLintEvaluationCandidates,
    DesignLintEvaluationPreparation,
    DesignLintFindingDisposition,
)
from .design_lint_finding_identity import candidate_fingerprint
from .design_lint_finding_models import DesignLintFinding


def resolve_finding_dispositions(
    prepared: DesignLintEvaluationPreparation,
    candidate_results: DesignLintEvaluationCandidates,
) -> DesignLintFindingDisposition:
    """Apply reviewed modes and ignores without changing candidate evidence."""
    findings: list[DesignLintFinding] = []
    seen: set[str] = set()
    ignore_index = prepared.rule_modes.policy_indexes.ignore_index
    for item in candidate_results.items:
        key = candidate_fingerprint(item)
        if key in seen:
            return DesignLintFindingDisposition(
                seen=frozenset(seen),
                findings=tuple(findings),
                issue=f"Multiple candidates share fingerprint {key} for rule {item.rule_id}",
            )
        seen.add(key)
        override = prepared.rule_modes.overrides.get(item.rule_id)
        mode: Literal["review", "block", "off"] = prepared.rule_modes.mode_for(item.rule_id)
        ignored = ignore_index.get(key)
        if ignored is not None and ignored.rule_id != item.rule_id:
            return DesignLintFindingDisposition(
                seen=frozenset(seen),
                findings=tuple(findings),
                issue=f"Ignore {key} names the wrong rule",
            )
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
                    if ignored is not None
                    else None
                ),
            )
        )
    stale_ignores = tuple(
        ignore for ignore in ignore_index.values() if ignore.fingerprint not in seen
    )
    return DesignLintFindingDisposition(
        seen=frozenset(seen),
        findings=tuple(findings),
        stale_ignores=stale_ignores,
    )
