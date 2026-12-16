"""Check retained return-distribution findings against their typed evidence."""

from collections import Counter

from .connector_return_distribution_models import ConnectorReturnDistributionCoverageReport
from .design_lint_finding_models import DesignLintFinding
from .design_lint_return_distribution_candidate_evidence import (
    ConnectorReturnDistributionFindingEvidence,
    project_return_distribution_evidence,
)


def validate_return_distribution_findings(
    coverage: ConnectorReturnDistributionCoverageReport,
    findings: tuple[DesignLintFinding, ...],
) -> None:
    """Require the complete multiset of projected evidence, regardless of disposition."""
    expected = Counter(
        tuple(
            sorted(
                project_return_distribution_evidence(
                    ConnectorReturnDistributionFindingEvidence(coverage, entry)
                ).evidence.items()
            )
        )
        for entry in coverage.entries
        if coverage.status in {"COMPLETE", "INCOMPLETE"}
        and entry.status in {"OUT_OF_RANGE", "INCOMPLETE"}
    )
    actual = Counter(
        tuple(sorted(finding.evidence.items()))
        for finding in findings
        if finding.rule_id == "connector.return_distribution"
    )
    if actual != expected:
        raise ValueError(
            "Connector return-distribution findings must match source-bound coverage rows"
        )
