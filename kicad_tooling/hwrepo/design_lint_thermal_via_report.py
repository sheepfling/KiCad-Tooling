"""Validate thermal-via findings against retained coverage."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence

from .design_lint_finding_models import DesignLintFinding
from .design_lint_pcb_thermal_via_candidate_evidence import (
    PcbThermalViaFindingEvidence,
    project_pcb_thermal_via_evidence,
)
from .pcb_thermal_via_records import (
    PcbThermalViaCoverageReport,
)


def validate_thermal_via_findings(
    coverage: PcbThermalViaCoverageReport,
    findings: Sequence[DesignLintFinding],
) -> None:
    """Require the full evidence projection for each incomplete or blocked result."""
    sources = (
        (PcbThermalViaFindingEvidence(coverage),)
        if coverage.status == "BLOCKED"
        else tuple(
            PcbThermalViaFindingEvidence(coverage, entry)
            for entry in coverage.entries
            if coverage.status in {"COMPLETE", "INCOMPLETE"} and entry.status == "INCOMPLETE"
        )
    )
    expected = Counter(
        tuple(sorted(project_pcb_thermal_via_evidence(source).evidence.items()))
        for source in sources
    )
    actual = Counter(
        tuple(sorted(finding.evidence.items()))
        for finding in findings
        if finding.rule_id == "pcb.thermal_via_coverage"
    )
    if actual != expected:
        raise ValueError("Thermal-via findings must match source-bound coverage rows")
