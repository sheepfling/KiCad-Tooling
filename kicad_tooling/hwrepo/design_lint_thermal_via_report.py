"""Validate thermal-via findings against retained coverage."""

from __future__ import annotations

from collections.abc import Sequence

from .design_lint_finding_models import DesignLintFinding
from .pcb_thermal_via_models import PcbThermalViaCoverageReport


def validate_thermal_via_findings(
    coverage: PcbThermalViaCoverageReport,
    findings: Sequence[DesignLintFinding],
) -> None:
    """Require one finding per incomplete requirement or blocked scan."""
    if coverage.status == "BLOCKED":
        expected = 1
    elif coverage.status in {"COMPLETE", "INCOMPLETE"}:
        expected = sum(entry.status == "INCOMPLETE" for entry in coverage.entries)
    else:
        expected = 0
    actual = sum(finding.rule_id == "pcb.thermal_via_coverage" for finding in findings)
    if actual != expected:
        raise ValueError("Thermal-via findings must match source-bound coverage rows")
