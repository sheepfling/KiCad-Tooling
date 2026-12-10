"""Capture and replay retained I2C pull-up report candidate sources."""

from __future__ import annotations

from collections.abc import Iterable

from .design_lint_i2c_pullup_candidate_evidence import (
    I2cPullupCandidate,
    I2cPullupCandidateEvidence,
    i2c_pullup_candidate_from_source_evidence,
)
from .design_lint_types import Candidate
from .i2c_pullup_heuristics import (
    I2cLowEquivalentResistanceObservation,
    I2cMultiplePullupRailFamilies,
    I2cPullupGap,
)
from .i2c_pullup_models import I2cPullupHeuristicCoverage
from .i2c_pullup_report_source_models import (
    I2cLowEquivalentResistanceReportSource,
    I2cMultiplePullupRailFamiliesReportSource,
    I2cPullupCandidateReportSource,
    I2cPullupCandidateReportSourceScan,
    I2cPullupGapReportSource,
    I2cPullupVoltageCoverageReportSource,
)
from .i2c_pullup_voltage_models import I2cPullupVoltageCoverageEntry
from .model_primitives import Digest

I2C_PULLUP_CANDIDATE_RULE_IDS = frozenset(
    {
        "bus.i2c_missing_pullup",
        "bus.i2c_low_equivalent_resistance",
        "bus.i2c_multiple_pullup_rail_families",
        "bus.i2c_pullup_input_limit_coverage",
    }
)


def capture_i2c_pullup_candidate_report_source_scan(
    candidates: Iterable[Candidate],
    coverage: I2cPullupHeuristicCoverage,
    netlist_sha256: Digest | None,
) -> I2cPullupCandidateReportSourceScan:
    """Capture all I2C pull-up sources and their contract/netlist identity."""
    rows: list[I2cPullupCandidateReportSource] = []
    for candidate in candidates:
        if candidate.rule_id not in I2C_PULLUP_CANDIDATE_RULE_IDS:
            continue
        match candidate:
            case I2cPullupCandidate(source_evidence=source):
                rows.append(_report_source_for_evidence(source))
            case _:
                raise ValueError("I2C pull-up findings require typed candidate source evidence")
    return I2cPullupCandidateReportSourceScan(
        netlist_sha256=netlist_sha256,
        contract_source_path=coverage.source_path,
        contract_source_sha256=coverage.source_sha256,
        candidates=tuple(rows),
    )


def i2c_pullup_candidates_from_report_source_scan(
    source_scan: I2cPullupCandidateReportSourceScan,
) -> tuple[I2cPullupCandidate, ...]:
    """Rebuild each stable finding candidate from its typed report source row."""
    return tuple(
        i2c_pullup_candidate_from_source_evidence(_evidence_from_report_source(row))
        for row in source_scan.candidates
    )


def _report_source_for_evidence(
    source: I2cPullupCandidateEvidence,
) -> I2cPullupCandidateReportSource:
    match source:
        case I2cPullupGap():
            return I2cPullupGapReportSource(kind="missing_pullup", evidence=source)
        case I2cLowEquivalentResistanceObservation():
            return I2cLowEquivalentResistanceReportSource(
                kind="low_equivalent_resistance",
                evidence=source,
            )
        case I2cMultiplePullupRailFamilies():
            return I2cMultiplePullupRailFamiliesReportSource(
                kind="multiple_pullup_rail_families",
                evidence=source,
            )
        case I2cPullupVoltageCoverageEntry(status="OPEN"):
            return I2cPullupVoltageCoverageReportSource(
                kind="pullup_input_limit_coverage",
                evidence=source,
            )
        case I2cPullupVoltageCoverageEntry():
            raise ValueError("Only open I2C pull-up voltage coverage creates a finding")
        case _:
            raise TypeError("Unsupported I2C pull-up candidate source evidence")


def _evidence_from_report_source(
    source: I2cPullupCandidateReportSource,
) -> I2cPullupCandidateEvidence:
    match source:
        case I2cPullupGapReportSource(evidence=evidence):
            return evidence
        case I2cLowEquivalentResistanceReportSource(evidence=evidence):
            return evidence
        case I2cMultiplePullupRailFamiliesReportSource(evidence=evidence):
            return evidence
        case I2cPullupVoltageCoverageReportSource(evidence=evidence):
            return evidence
        case _:
            raise TypeError("Unsupported I2C pull-up report source row")
