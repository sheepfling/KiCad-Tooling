"""Verify retained finding identities against their evidence."""

from .design_lint_finding_models import DesignLintFinding
from .design_lint_fingerprint import design_lint_fingerprint


def validate_finding_fingerprints(findings: tuple[DesignLintFinding, ...]) -> None:
    """Reject duplicate or altered finding identities in current reports."""
    seen: set[str] = set()
    for finding in findings:
        expected = design_lint_fingerprint(finding.rule_id, finding.subject, finding.evidence)
        if finding.fingerprint != expected:
            raise ValueError("Finding fingerprint must match retained rule, subject and evidence")
        if expected in seen:
            raise ValueError("Finding fingerprints must be unique within a report")
        seen.add(expected)
