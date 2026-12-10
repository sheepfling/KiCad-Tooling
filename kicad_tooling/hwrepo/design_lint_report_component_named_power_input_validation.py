"""Replay named component power-input findings from retained source rows."""

from __future__ import annotations

from dataclasses import dataclass

from .component_named_power_input_report_candidates import (
    named_power_input_candidate_from_source,
)
from .component_named_power_input_report_models import (
    NAMED_POWER_INPUT_RULE_IDS,
)
from .component_peer_pin_models import ComponentPeerPinRuleCoverage
from .design_lint_finding_models import DesignLintFinding
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .model_primitives import Digest


@dataclass(frozen=True, slots=True)
class ComponentNamedPowerInputValidationInput:
    """Coverage and finding context needed for the named power-input route."""

    coverage: tuple[ComponentPeerPinRuleCoverage, ...]
    findings: tuple[DesignLintFinding, ...]
    report_netlist_sha256: Digest | None
    findings_complete: bool
    require_source_rows: bool


def validate_component_named_power_input_sources(
    inputs: ComponentNamedPowerInputValidationInput,
) -> None:
    """Require current-schema rows and bind each named finding to its exact source."""
    coverage_by_rule = {item.rule_id: item for item in inputs.coverage}
    named_findings = tuple(
        finding for finding in inputs.findings if finding.rule_id in NAMED_POWER_INPUT_RULE_IDS
    )
    require_rows = (
        inputs.require_source_rows
        and inputs.findings_complete
        and (inputs.report_netlist_sha256 is not None or bool(named_findings))
    )
    if require_rows:
        missing_rules = NAMED_POWER_INPUT_RULE_IDS - coverage_by_rule.keys()
        if missing_rules:
            raise ValueError("Design-lint schema v49 requires named component power-input coverage")

    for rule_id in NAMED_POWER_INPUT_RULE_IDS:
        item = coverage_by_rule.get(rule_id)
        if item is None:
            continue
        sources = item.named_power_input_sources
        if require_rows and sources is None:
            raise ValueError(
                "Design-lint schema v49 requires named component power-input source rows"
            )
        if sources is not None and inputs.findings_complete:
            validate_report_candidate_projection(
                inputs.findings,
                tuple(named_power_input_candidate_from_source(source) for source in sources),
                {rule_id},
                "Named component power-input findings must match retained source rows",
            )
