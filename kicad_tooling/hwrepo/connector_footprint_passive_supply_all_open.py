"""Review passive named supply contacts left open across similar connectors."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .connector_footprint_peer_pin_types import ConnectorFootprintPeerPinScan
from .connector_identity import is_named_supply_function
from .design_lint_connector_footprint_all_open_candidate_evidence import (
    ConnectorFootprintAllOpenCandidate,
    ConnectorFootprintAllOpenEvidence,
)
from .design_lint_types import Candidate

RULE_ID: Literal["connector.footprint_passive_supply_all_open"] = (
    "connector.footprint_passive_supply_all_open"
)


@dataclass(frozen=True, slots=True)
class PassiveSupplyAllOpenEvaluation:
    """Candidates and coverage counts for passive supplies open across peers."""

    candidates: tuple[Candidate, ...]
    candidate_count: int
    unanchored_count: int


def evaluate_footprint_passive_supply_all_open(
    scan: ConnectorFootprintPeerPinScan,
) -> PassiveSupplyAllOpenEvaluation:
    """Review a named passive supply contact unassigned on every eligible peer."""
    eligible = tuple(
        item
        for item in scan.named_all_open
        if item.pin_electrical_type.strip().casefold() == "passive"
        and is_named_supply_function(item.pin_function)
        and len(item.assignments) >= 2
        and all(not nets for nets in item.assignments.values())
    )
    anchored = tuple(item for item in eligible if item.common_anchor_pin_numbers)
    candidates = tuple(
        ConnectorFootprintAllOpenCandidate.from_source_evidence(
            ConnectorFootprintAllOpenEvidence(scan=scan, item=item, kind="passive_supply")
        )
        for item in anchored
    )
    return PassiveSupplyAllOpenEvaluation(
        candidates=candidates,
        candidate_count=len(eligible),
        unanchored_count=len(eligible) - len(anchored),
    )
