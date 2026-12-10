"""Reconcile retained same-voltage power-input sources with report findings."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_finding_models import DesignLintFinding
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .design_lint_same_voltage_power_input_report_candidates import (
    RULE_ID,
    same_voltage_power_input_candidate_from_source,
)
from .model_primitives import Digest
from .same_voltage_power_input_report_models import SameVoltagePowerInputSplitSource


@dataclass(frozen=True, slots=True)
class SameVoltagePowerInputReportValidationInput:
    """Serialized source rows and their report-level identity and completeness."""

    findings: tuple[DesignLintFinding, ...]
    source_rows: tuple[SameVoltagePowerInputSplitSource, ...] | None
    report_netlist_sha256: Digest | None
    require_source_rows: bool
    findings_complete: bool


def validate_same_voltage_power_input_findings(
    inputs: SameVoltagePowerInputReportValidationInput,
) -> None:
    """Require current-schema source rows to reconstruct each exact finding."""
    source_rows = inputs.source_rows
    if source_rows is None:
        if inputs.require_source_rows and inputs.findings_complete:
            raise ValueError("Design-lint schema v33 requires same-voltage power-input sources")
        return
    if any(item.netlist_sha256 != inputs.report_netlist_sha256 for item in source_rows):
        raise ValueError("Same-voltage power-input sources must match the report netlist")
    if not inputs.findings_complete:
        return
    validate_report_candidate_projection(
        inputs.findings,
        tuple(same_voltage_power_input_candidate_from_source(item) for item in source_rows),
        {RULE_ID},
        "Same-voltage power-input findings must match retained source rows",
    )
