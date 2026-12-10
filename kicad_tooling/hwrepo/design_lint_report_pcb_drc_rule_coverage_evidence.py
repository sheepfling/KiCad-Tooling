"""Typed PCB DRC requirement reports passed into saved-report validation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from .pcb_drc_models import (
    PcbDifferentialPairRuleCoverageReport,
    PcbSignalPathRuleCoverageReport,
)


@dataclass(frozen=True, slots=True)
class PcbDrcRuleCoverageEvidence:
    """Retained source-bound coverage for authored pair and signal-path rules."""

    differential_pair: PcbDifferentialPairRuleCoverageReport
    signal_path: PcbSignalPathRuleCoverageReport


class PcbDrcRuleCoverageReportSource(Protocol):
    """Report fields needed to construct the typed PCB DRC requirement group."""

    pcb_differential_pair_rules: PcbDifferentialPairRuleCoverageReport
    pcb_signal_path_rules: PcbSignalPathRuleCoverageReport


def pcb_drc_rule_coverage_evidence_from_report(
    report: PcbDrcRuleCoverageReportSource,
) -> PcbDrcRuleCoverageEvidence:
    """Project report-owned DRC requirement fields into the validation group."""
    return PcbDrcRuleCoverageEvidence(
        differential_pair=report.pcb_differential_pair_rules,
        signal_path=report.pcb_signal_path_rules,
    )
