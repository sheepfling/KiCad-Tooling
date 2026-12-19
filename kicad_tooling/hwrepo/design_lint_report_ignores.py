"""Validate retained exact-ignore decisions in current lint reports."""

from .design_lint_finding_models import DesignLintFinding, DesignLintIgnore
from .design_lint_ignore_expiry import decision_expired


def _decision_key(item: DesignLintIgnore) -> tuple[str, str]:
    return item.rule_id, item.fingerprint


def validate_retained_ignores(
    findings: tuple[DesignLintFinding, ...],
    decisions: tuple[DesignLintIgnore, ...] | None,
    stale: tuple[DesignLintIgnore, ...],
    expired: tuple[DesignLintIgnore, ...],
    review_date: str | None,
) -> None:
    """Check dispositions and retained policy partitions against exact decisions."""
    if decisions is None:
        if any(item.disposition == "IGNORED" for item in findings) or stale or expired:
            raise ValueError("Ignored findings require retained policy decisions")
        return
    by_key = {item.fingerprint: item for item in decisions}
    if len(by_key) != len(decisions):
        raise ValueError("Retained ignore fingerprints must be unique")
    if review_date is None and any(item.valid_through for item in decisions):
        raise ValueError("Expiring retained ignores require a review date")
    observed = {item.fingerprint for item in findings}
    if sorted(stale, key=_decision_key) != sorted(
        (item for item in decisions if item.fingerprint not in observed), key=_decision_key
    ):
        raise ValueError("Stale ignores must match retained policy decisions")
    if sorted(expired, key=_decision_key) != sorted(
        (item for item in decisions if decision_expired(item, review_date)), key=_decision_key
    ):
        raise ValueError("Expired ignores must match retained policy decisions")
    for finding in findings:
        decision = by_key.get(finding.fingerprint)
        if decision is not None and decision.rule_id != finding.rule_id:
            raise ValueError("Retained ignore rule must match its finding")
        active = decision is not None and not decision_expired(decision, review_date)
        if finding.disposition == "IGNORED" and (
            not active or decision is None or finding.reason != decision.reason
        ):
            raise ValueError("Ignored finding must match an active retained policy decision")
        if active and finding.disposition == "OPEN":
            raise ValueError("Active retained ignore cannot leave a finding open")
