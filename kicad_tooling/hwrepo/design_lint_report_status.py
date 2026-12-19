"""Check that a saved report status does not conceal open findings."""

from .design_lint_finding_models import DesignLintFinding, DesignLintIgnore, DesignLintRuleOverride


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
