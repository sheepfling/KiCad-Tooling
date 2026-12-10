"""Reconcile I2C mismatch and collision findings with authored-map coverage."""

from __future__ import annotations

from .design_lint_finding_models import DesignLintFinding
from .design_lint_i2c_candidates import (
    i2c_address_candidates,
    i2c_responder_coverage_candidates,
)
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .i2c_address_models import I2cAddressCoverageReport

_I2C_ADDRESS_RULE_IDS = frozenset(
    {
        "bus.i2c_address_mismatch",
        "bus.i2c_address_collision",
        "bus.i2c_unmapped_responder",
    }
)
_FINDING_MISMATCH = "I2C address findings must match source-bound coverage rows"


def validate_i2c_address_findings(
    coverage: I2cAddressCoverageReport,
    findings: tuple[DesignLintFinding, ...],
    *,
    complete: bool,
    include_unmapped: bool = False,
    require_complete_unmapped_scan: bool = False,
) -> None:
    """Rebuild all enabled I2C address findings from retained coverage evidence."""
    if not complete:
        return

    expected_candidates = list(i2c_address_candidates(coverage))
    if include_unmapped:
        inventory = coverage.unmapped_responder_coverage
        if require_complete_unmapped_scan and inventory.status != "COMPLETE":
            raise ValueError("I2C responder findings require a complete source-bound inventory")
        if inventory.status == "COMPLETE":
            expected_candidates.extend(i2c_responder_coverage_candidates(coverage))

    active_rule_ids = (
        _I2C_ADDRESS_RULE_IDS
        if include_unmapped
        else _I2C_ADDRESS_RULE_IDS - {"bus.i2c_unmapped_responder"}
    )
    validate_report_candidate_projection(
        findings,
        expected_candidates,
        active_rule_ids,
        _FINDING_MISMATCH,
    )
