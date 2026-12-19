"""Check that a saved report status does not conceal open findings."""

from .design_lint_finding_models import DesignLintFinding


def validate_finding_status(status: str, findings: tuple[DesignLintFinding, ...]) -> None:
    """A passing report cannot contain an open review or blocking finding."""
    if status == "PASS" and any(item.disposition == "OPEN" for item in findings):
        raise ValueError("A PASS design-lint report cannot contain open findings")
