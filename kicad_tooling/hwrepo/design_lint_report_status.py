"""Check that a saved report status does not conceal open findings."""

from .design_lint_finding_models import DesignLintFinding, DesignLintIgnore, DesignLintRuleOverride
from .design_lint_ignore_expiry import decision_expired, validate_review_day
from .design_lint_rule_models import DesignLintRuleCatalog


def validate_finding_status(status: str, findings: tuple[DesignLintFinding, ...]) -> None:
    """A passing report cannot contain an open review or blocking finding."""
    if status == "PASS" and any(item.disposition == "OPEN" for item in findings):
        raise ValueError("A PASS design-lint report cannot contain open findings")


def validate_policy_status(
    status: str,
    stale: tuple[DesignLintIgnore, ...],
    expired: tuple[DesignLintIgnore, ...],
    expired_rules: tuple[DesignLintRuleOverride, ...],
) -> None:
    """Prevent passing saved reports from concealing unresolved policy decisions."""
    if status == "PASS" and (stale or expired or expired_rules):
        raise ValueError("A PASS design-lint report cannot contain unresolved policy decisions")


def validate_expired_policy_evidence(
    review_date: str | None,
    expired: tuple[DesignLintIgnore, ...],
    expired_rules: tuple[DesignLintRuleOverride, ...],
    rules: tuple[DesignLintRuleOverride, ...],
) -> None:
    """Require retained expiry records to match the report's dated policy evidence."""
    validate_review_day(review_date)
    if any(not decision_expired(item, review_date) for item in (*expired, *expired_rules)):
        raise ValueError("Expired policy evidence requires a review date after its validity")
    expected = {item.rule_id: item for item in rules}
    expected_expired = {item.rule_id: item for item in rules if decision_expired(item, review_date)}
    if (
        len(expected) != len(rules)
        or len({item.rule_id for item in expired_rules}) != len(expired_rules)
        or {item.rule_id: item for item in expired_rules} != expected_expired
    ):
        raise ValueError("Expired rule overrides must match unique retained rule overrides")


def validate_stale_ignore_evidence(
    findings: tuple[DesignLintFinding, ...], stale: tuple[DesignLintIgnore, ...]
) -> None:
    """A stale exact ignore cannot refer to a finding retained in the same report."""
    fingerprints = {item.fingerprint for item in findings}
    if len({item.fingerprint for item in stale}) != len(stale) or any(
        item.fingerprint in fingerprints for item in stale
    ):
        raise ValueError("Stale ignores must have unique fingerprints absent from findings")


def validate_finding_override_evidence(
    findings: tuple[DesignLintFinding, ...],
    rules: tuple[DesignLintRuleOverride, ...],
    review_date: str | None,
    catalog: DesignLintRuleCatalog | None = None,
) -> None:
    """Check finding modes against active, explicitly retained project decisions."""
    active = {item.rule_id: item for item in rules if not decision_expired(item, review_date)}
    defaults = {item.rule_id: item.default_mode for item in catalog.rules} if catalog else {}
    for finding in findings:
        override = active.get(finding.rule_id)
        if (
            override is None
            and finding.rule_id in defaults
            and finding.mode != defaults[finding.rule_id]
        ):
            raise ValueError("Finding mode must match the catalog or an active rule override")
        if override is not None and (
            finding.mode != override.mode
            or (finding.disposition == "RULE_OFF" and finding.reason != override.reason)
        ):
            raise ValueError("Finding mode and off reason must match the active rule override")
