"""Review named power outputs left open on every connector alias."""

from __future__ import annotations

from dataclasses import dataclass

from .connector_footprint_peer_pin_types import ConnectorFootprintPeerPinScan
from .connector_identity import (
    is_named_supply_function,
    is_return_function,
    pin_function_is_generic,
)
from .design_lint_connector_footprint_all_open_candidate_evidence import (
    ConnectorFootprintAllOpenCandidate,
    ConnectorFootprintAllOpenEvidence,
)
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate

RULE_ID: DesignLintRuleId = "connector.footprint_named_power_output_all_open"


@dataclass(frozen=True, slots=True)
class NamedPowerOutputAllOpenEvaluation:
    """Candidates and coverage counts for named outputs open on every peer."""

    candidates: tuple[Candidate, ...]
    candidate_count: int
    unanchored_count: int


def evaluate_footprint_named_power_output_all_open(
    scan: ConnectorFootprintPeerPinScan,
) -> NamedPowerOutputAllOpenEvaluation:
    """Review explicit native power-output pins left open across eligible aliases."""
    eligible = tuple(
        item
        for item in scan.named_all_open
        if item.pin_electrical_type.strip().casefold() == "power_out"
        and not pin_function_is_generic(item.pin_function)
        and not is_named_supply_function(item.pin_function)
        and not is_return_function(item.pin_function)
        and len(item.assignments) >= 2
        and all(not nets for nets in item.assignments.values())
    )
    anchored = tuple(item for item in eligible if item.common_anchor_pin_numbers)
    candidates = tuple(
        ConnectorFootprintAllOpenCandidate.from_source_evidence(
            ConnectorFootprintAllOpenEvidence(scan=scan, item=item, kind="power_output")
        )
        for item in anchored
    )
    return NamedPowerOutputAllOpenEvaluation(
        candidates=candidates,
        candidate_count=len(eligible),
        unanchored_count=len(eligible) - len(anchored),
    )
