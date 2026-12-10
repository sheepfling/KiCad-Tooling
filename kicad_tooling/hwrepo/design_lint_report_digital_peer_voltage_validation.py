"""Reconcile peer-voltage findings with typed report-retained source rows."""

from __future__ import annotations

from .design_lint_digital_peer_voltage_candidates import (
    digital_peer_voltage_candidates_from_sources,
)
from .design_lint_finding_models import DesignLintFinding
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .design_lint_rule_types import DesignLintRuleId
from .digital_peer_voltage_models import DigitalPeerVoltageRuleCoverage
from .model_primitives import Digest

_RULE_IDS: frozenset[DesignLintRuleId] = frozenset(
    {"bus.spi_peer_voltage_review", "bus.serial_peer_voltage_review"}
)
_FINDING_MISMATCH = "Digital-peer voltage findings must match retained source rows"
_SOURCE_REQUIRED = "Design-lint schema v17+ requires digital-peer voltage candidate sources"


def validate_digital_peer_voltage_findings(
    coverage: tuple[DigitalPeerVoltageRuleCoverage, ...],
    findings: tuple[DesignLintFinding, ...],
    netlist_sha256: Digest | None,
    *,
    complete: bool,
    require_source_rows: bool,
) -> None:
    """Validate legacy counts or exact v17 source-to-finding projections."""
    rule_ids = tuple(item.rule_id for item in coverage)
    if len(rule_ids) != len(set(rule_ids)):
        raise ValueError("Digital-peer voltage coverage entries must use unique rule IDs")
    if any(item.netlist_sha256 != netlist_sha256 for item in coverage):
        raise ValueError("Digital-peer voltage coverage must use this report's netlist")
    if require_source_rows and any(item.candidate_sources is None for item in coverage):
        raise ValueError(_SOURCE_REQUIRED)
    if not complete:
        return

    coverage_by_rule = {item.rule_id: item for item in coverage}
    source_rule_ids = frozenset(
        item.rule_id for item in coverage if item.candidate_sources is not None
    )
    legacy_rule_ids = frozenset(item.rule_id for item in coverage if item.candidate_sources is None)
    for rule_id in legacy_rule_ids:
        expected_count = coverage_by_rule[rule_id].candidate_group_count
        actual_count = sum(finding.rule_id == rule_id for finding in findings)
        if actual_count != expected_count:
            raise ValueError("Digital-peer voltage candidate counts must match report findings")

    candidates = digital_peer_voltage_candidates_from_sources(
        source
        for item in coverage
        if item.candidate_sources is not None
        for source in item.candidate_sources
    )
    compared_rule_ids = _RULE_IDS if require_source_rows else source_rule_ids
    validate_report_candidate_projection(
        findings,
        candidates,
        compared_rule_ids,
        _FINDING_MISMATCH,
    )
