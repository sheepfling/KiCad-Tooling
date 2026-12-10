"""Review named signal contacts left open across footprint-alias connectors."""

from __future__ import annotations

from dataclasses import dataclass

from .connector_footprint_peer_pin_types import (
    SIGNAL_ELECTRICAL_TYPES,
    ConnectorFootprintPeerPinScan,
)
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

RULE_ID: DesignLintRuleId = "connector.footprint_named_signal_all_open"


@dataclass(frozen=True, slots=True)
class NamedSignalAllOpenEvaluation:
    """Candidates and coverage counts for named signal pins open on every peer."""

    candidates: tuple[Candidate, ...]
    candidate_count: int
    unanchored_count: int


def evaluate_footprint_named_signal_all_open(
    scan: ConnectorFootprintPeerPinScan,
) -> NamedSignalAllOpenEvaluation:
    """Review explicit signal contacts unassigned across eligible connector aliases."""
    eligible = tuple(
        item
        for item in scan.named_all_open
        if item.pin_electrical_type.strip().casefold() in SIGNAL_ELECTRICAL_TYPES
        and not pin_function_is_generic(item.pin_function)
        and not is_named_supply_function(item.pin_function)
        and not is_return_function(item.pin_function)
        and len(item.assignments) >= 2
        and all(not nets for nets in item.assignments.values())
    )
    anchored = tuple(item for item in eligible if item.common_anchor_pin_numbers)
    candidates = tuple(
        ConnectorFootprintAllOpenCandidate.from_source_evidence(
            ConnectorFootprintAllOpenEvidence(scan=scan, item=item, kind="signal")
        )
        for item in anchored
    )
    return NamedSignalAllOpenEvaluation(
        candidates=candidates,
        candidate_count=len(eligible),
        unanchored_count=len(eligible) - len(anchored),
    )
