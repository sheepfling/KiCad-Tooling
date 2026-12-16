"""Reconcile mapped I2C address findings with source-bound coverage."""

from collections import Counter

from .design_lint_finding_models import DesignLintFinding
from .design_lint_i2c_candidates import i2c_address_candidates
from .i2c_address_models import I2cAddressCoverageReport

_MAPPED_RULES = frozenset({"bus.i2c_address_mismatch", "bus.i2c_address_collision"})


def validate_i2c_address_findings(
    coverage: I2cAddressCoverageReport, findings: tuple[DesignLintFinding, ...]
) -> None:
    """Verify mapped findings using the same grouping and projection as evaluation."""
    expected = Counter(
        (candidate.rule_id, tuple(sorted(candidate.evidence.items())))
        for candidate in i2c_address_candidates(coverage)
    )
    actual = Counter(
        (finding.rule_id, tuple(sorted(finding.evidence.items())))
        for finding in findings
        if finding.rule_id in _MAPPED_RULES
    )
    if expected != actual:
        raise ValueError("I2C address findings must match source-bound coverage rows")
