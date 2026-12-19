"""Construct canonical identities for synthetic retained-finding fixtures."""

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding
from kicad_tooling.hwrepo.design_lint_fingerprint import design_lint_fingerprint


def canonical_finding(finding: DesignLintFinding) -> DesignLintFinding:
    """Bind a synthetic finding to its actual evidence."""
    return finding.model_copy(
        update={
            "fingerprint": design_lint_fingerprint(
                finding.rule_id, finding.subject, finding.evidence
            )
        }
    )
