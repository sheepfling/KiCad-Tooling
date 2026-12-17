"""Run the configured thermal-via coverage predicate on captured PCB evidence."""

from __future__ import annotations

from .contract_coach_models import ContractCoachReport
from .design_lint_pcb_coverage_common import PcbGeometrySourceEvidence, PcbRuleMode
from .design_lint_policy_models import DesignLintPolicy
from .pcb_thermal_via_coverage import pcb_thermal_via_coverage
from .pcb_thermal_via_records import (
    PcbThermalViaCoverageReport,
)


def scan_project_thermal_via_coverage(
    policy: DesignLintPolicy,
    coach: ContractCoachReport,
    evidence: PcbGeometrySourceEvidence,
    *,
    mode: PcbRuleMode,
) -> PcbThermalViaCoverageReport:
    """Bind the authored map to the same native snapshot and netlist scan."""
    return pcb_thermal_via_coverage(
        policy.pcb_thermal_via_map,
        evidence=evidence,
        netlist_sha256=coach.netlist_sha256,
        netlist=coach.observed,
        mode=mode,
    )
