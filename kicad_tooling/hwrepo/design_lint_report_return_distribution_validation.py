"""Reconcile return-distribution findings with their source coverage entries."""

from __future__ import annotations

from .connector_return_distribution_models import ConnectorReturnDistributionCoverageReport
from .design_lint_finding_models import DesignLintFinding
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .design_lint_return_distribution_candidates import return_distribution_candidates

_FINDING_RULE_IDS = frozenset({"connector.return_distribution"})
_FINDING_MISMATCH = (
    "Connector return-distribution findings must match source-bound coverage entries"
)


def validate_return_distribution_findings(
    coverage: ConnectorReturnDistributionCoverageReport,
    findings: tuple[DesignLintFinding, ...],
    *,
    complete: bool,
) -> None:
    """Require each published finding to match its exact live candidate projection."""
    if not complete:
        return

    candidates = return_distribution_candidates(coverage)
    profiles: set[str] = set()
    for candidate in candidates:
        profile = candidate.evidence.get("profile")
        if profile is None or len(profile) != 1 or profile[0] in profiles:
            raise ValueError(_FINDING_MISMATCH)
        profiles.add(profile[0])

    validate_report_candidate_projection(
        findings,
        candidates,
        _FINDING_RULE_IDS,
        _FINDING_MISMATCH,
    )
