"""Pure deltas shared by pairwise history and ordered timeline views."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping

from .comparison_change import change_state
from .findings_view_models import ReviewFinding, finding_fingerprint
from .native_project_validation_models import CheckEvidence
from .review_overview_models import OverviewKind
from .verification_history_models import (
    CheckState,
    HistoryArtifactChange,
    HistoryCheckChange,
    HistoryEvidence,
    HistoryEvidenceChange,
    HistoryFindingChange,
    HistoryRelease,
    HistorySourceChange,
    release_artifact_comparison_deltas,
)
from .verification_history_snapshot_models import SavedSnapshot


def evidence(snapshot: SavedSnapshot, kind: OverviewKind) -> HistoryEvidence:
    """Return selected evidence or an explicit unselected record."""
    return next(
        (item for item in snapshot.evidence if item.kind == kind),
        HistoryEvidence(
            kind=kind, status="NOT_RUN", captured_freshness="NOT_SELECTED", integrity="NOT_SELECTED"
        ),
    )


def evidence_inventory(snapshot: SavedSnapshot) -> tuple[HistoryEvidence, ...]:
    """Return stable evidence categories, including ones not selected in an overview."""
    kinds: tuple[OverviewKind, ...] = (
        "native",
        "findings",
        "parts",
        "three_d",
        "simulation",
        "verification",
    )
    return tuple(evidence(snapshot, kind) for kind in kinds)


def evidence_changes(
    before: SavedSnapshot, after: SavedSnapshot
) -> tuple[HistoryEvidenceChange, ...]:
    """Compare the selected and explicitly unselected evidence categories."""
    return tuple(
        HistoryEvidenceChange(
            kind=item.kind,
            change=change_state(item, other),
            before=item,
            after=other,
        )
        for item, other in zip(evidence_inventory(before), evidence_inventory(after), strict=True)
    )


def source_changes(before: SavedSnapshot, after: SavedSnapshot) -> tuple[HistorySourceChange, ...]:
    old, new = before.identity.source_hashes, after.identity.source_hashes
    return tuple(
        HistorySourceChange(
            path=path,
            change=change_state(old.get(path), new.get(path)),
            before_sha256=old.get(path),
            after_sha256=new.get(path),
        )
        for path in sorted(old.keys() | new.keys())
    )


def _check_state(snapshot: SavedSnapshot, name: str) -> CheckState:
    if snapshot.native is not None:
        check = snapshot.native.checks.get(name)
        return "NOT_RUN" if check is None else check.status
    state = evidence(snapshot, "native").integrity
    if state == "NOT_SELECTED":
        return "NOT_RUN"
    if state == "MISSING":
        return "MISSING"
    if state == "STALE":
        return "STALE"
    return "UNAVAILABLE"


def check_changes(before: SavedSnapshot, after: SavedSnapshot) -> tuple[HistoryCheckChange, ...]:
    old: Mapping[str, CheckEvidence] = before.native.checks if before.native is not None else {}
    new: Mapping[str, CheckEvidence] = after.native.checks if after.native is not None else {}
    result: list[HistoryCheckChange] = []
    for name in sorted(old.keys() | new.keys()):
        baseline, candidate = old.get(name), new.get(name)
        details: list[str] = []
        if baseline is not None and candidate is not None:
            if baseline.findings != candidate.findings:
                details.append(f"Findings: {baseline.findings} → {candidate.findings}")
            if baseline.error != candidate.error:
                details.append(f"Error: {baseline.error or 'none'} → {candidate.error or 'none'}")
        result.append(
            HistoryCheckChange(
                name=name,
                before=_check_state(before, name),
                after=_check_state(after, name),
                detail="; ".join(details),
            )
        )
    return tuple(result)


def _finding_groups(snapshot: SavedSnapshot) -> dict[tuple[str, str, str], list[ReviewFinding]]:
    groups: dict[tuple[str, str, str], list[ReviewFinding]] = defaultdict(list)
    if snapshot.findings is not None:
        for finding in snapshot.findings.findings:
            groups[(finding.origin, finding.rule, finding.title)].append(finding)
    return groups


def _finding_explanation(before: ReviewFinding, after: ReviewFinding) -> str:
    changed = sorted(
        key
        for key in before.evidence.keys() | after.evidence.keys()
        if before.evidence.get(key) != after.evidence.get(key)
    )
    details = [
        f"Evidence fields changed: {', '.join(changed)}"
        if changed
        else "No evidence field changed; compare the retained finding records"
    ]
    if before.severity != after.severity:
        details.append(f"Severity: {before.severity} → {after.severity}")
    if before.description != after.description:
        details.append("Description changed")
    if before.markers != after.markers:
        details.append("Location markers changed")
    return "; ".join(details)


def finding_changes(
    before: SavedSnapshot, after: SavedSnapshot
) -> tuple[HistoryFindingChange, ...]:
    """Compare findings only when both selected source-bound reports are intact."""
    if before.findings is None or after.findings is None:
        return ()
    old, new = _finding_groups(before), _finding_groups(after)
    result: list[HistoryFindingChange] = []
    for key in sorted(old.keys() | new.keys()):
        prior, later = old.get(key, []), new.get(key, [])
        if len(prior) == len(later) == 1:
            left, right = prior[0], later[0]
            left_fingerprint = finding_fingerprint(left)
            right_fingerprint = finding_fingerprint(right)
            change = (
                "CHANGED_FINGERPRINT"
                if left_fingerprint != right_fingerprint
                else "CHANGED_DETAIL"
                if left != right
                else "UNCHANGED"
            )
            result.append(
                HistoryFindingChange(
                    origin=left.origin,
                    rule=left.rule,
                    title=left.title,
                    change=change,
                    before_fingerprint=left_fingerprint,
                    after_fingerprint=right_fingerprint,
                    explanation=_finding_explanation(left, right) if change != "UNCHANGED" else "",
                )
            )
            continue
        old_by_fingerprint = {finding_fingerprint(item): item for item in prior}
        new_by_fingerprint = {finding_fingerprint(item): item for item in later}
        for fingerprint in sorted(old_by_fingerprint.keys() | new_by_fingerprint.keys()):
            left, right = old_by_fingerprint.get(fingerprint), new_by_fingerprint.get(fingerprint)
            item = left or right
            assert item is not None
            result.append(
                HistoryFindingChange(
                    origin=item.origin,
                    rule=item.rule,
                    title=item.title,
                    change="ADDED"
                    if left is None
                    else "REMOVED"
                    if right is None
                    else "CHANGED_DETAIL"
                    if left != right
                    else "UNCHANGED",
                    before_fingerprint=fingerprint if left is not None else None,
                    after_fingerprint=fingerprint if right is not None else None,
                    explanation="Same rule and title have multiple findings; identity is not inferred."
                    if len(prior) > 1 or len(later) > 1
                    else "",
                )
            )
    return tuple(result)


def artifact_changes(
    before: HistoryRelease, after: HistoryRelease
) -> tuple[HistoryArtifactChange, ...]:
    return release_artifact_comparison_deltas(before, after)
