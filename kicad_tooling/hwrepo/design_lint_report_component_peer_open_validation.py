"""Validate source-bound report rows for generic component-peer open findings."""

from __future__ import annotations

from dataclasses import dataclass

from .component_peer_pin_models import ComponentPeerPinRuleCoverage
from .component_peer_pin_open_report_candidates import (
    generic_component_peer_open_candidate_from_source,
)
from .component_peer_pin_types import GENERIC_COMPONENT_PEER_OPEN_RULE_IDS
from .design_lint_finding_models import DesignLintFinding
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .model_primitives import Digest


@dataclass(frozen=True, slots=True)
class ComponentPeerOpenValidationInput:
    """Coverage and finding facts required to replay generic open-peer rows."""

    coverage: tuple[ComponentPeerPinRuleCoverage, ...]
    findings: tuple[DesignLintFinding, ...]
    report_netlist_sha256: Digest | None
    findings_complete: bool
    require_source_rows: bool


def validate_component_peer_open_sources(inputs: ComponentPeerOpenValidationInput) -> None:
    """Require current-schema rows and replay every retained open-peer finding."""
    coverage_by_rule = {item.rule_id: item for item in inputs.coverage}
    open_findings = tuple(
        finding
        for finding in inputs.findings
        if finding.rule_id in GENERIC_COMPONENT_PEER_OPEN_RULE_IDS
    )
    require_rows = (
        inputs.require_source_rows
        and inputs.findings_complete
        and (inputs.report_netlist_sha256 is not None or bool(open_findings))
    )
    if require_rows and GENERIC_COMPONENT_PEER_OPEN_RULE_IDS - coverage_by_rule.keys():
        raise ValueError("Design-lint schema v51 requires component peer open coverage")

    for rule_id in GENERIC_COMPONENT_PEER_OPEN_RULE_IDS:
        item = coverage_by_rule.get(rule_id)
        if item is None:
            continue
        sources = item.generic_peer_pin_open_sources
        if require_rows and sources is None:
            raise ValueError("Design-lint schema v51 requires component peer open source rows")
        if sources is not None and inputs.findings_complete:
            candidates = tuple(
                generic_component_peer_open_candidate_from_source(source) for source in sources
            )
            validate_report_candidate_projection(
                inputs.findings,
                candidates,
                {rule_id},
                "Generic component-peer open findings must match retained source rows",
            )
