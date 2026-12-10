"""Review split passive return contacts across connector aliases."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .connector_footprint_peer_pin_types import ConnectorFootprintPeerPinScan
from .connector_identity import is_return_function
from .design_lint_connector_footprint_named_divergence_evidence import (
    ConnectorFootprintNamedDivergenceCandidate,
    connector_footprint_named_divergence_candidate,
)

RULE_ID: Literal["connector.footprint_passive_return_assignment_divergence"] = (
    "connector.footprint_passive_return_assignment_divergence"
)


def footprint_passive_return_divergence_message(peer_assignment_group: str | None) -> str:
    """Render the return-domain review prompt from its optional authored scope."""
    message = (
        "Fitted connectors with distinct native symbols share the same value, footprint, "
        "complete pin inventory, and matching per-pin metadata. This passive return contact "
        "is assigned to different nets while another contact has one common assigned net. "
        "Review the approved pinout and intended return-domain separation; peer similarity "
        "does not prove these returns must be bonded."
    )
    if peer_assignment_group is not None:
        return message + " The comparison is scoped to a source-reviewed peer-assignment group."
    return message


@dataclass(frozen=True, slots=True)
class PassiveReturnDivergenceEvaluation:
    """Eligible return-pin groups and anchored review candidates."""

    candidates: tuple[ConnectorFootprintNamedDivergenceCandidate, ...]
    candidate_count: int
    unanchored_count: int


def evaluate_footprint_passive_return_assignment_divergence(
    scan: ConnectorFootprintPeerPinScan,
) -> PassiveReturnDivergenceEvaluation:
    """Review passive return functions split across source-comparable peers."""
    eligible = tuple(
        item
        for item in scan.named_divergences
        if item.pin_electrical_type.strip().casefold() == "passive"
        and is_return_function(item.pin_function)
        and len(item.assignments) >= 2
        and all(len(nets) == 1 for nets in item.assignments.values())
        and len({nets for nets in item.assignments.values()}) >= 2
    )
    anchored = tuple(item for item in eligible if item.common_anchor_pin_numbers)
    candidates = tuple(
        connector_footprint_named_divergence_candidate(
            item,
            RULE_ID,
            subject=f"{item.value} [{item.footprint}] pin {item.pin_number} ({item.pin_function})",
            message=footprint_passive_return_divergence_message(item.peer_assignment_group),
        )
        for item in anchored
    )
    return PassiveReturnDivergenceEvaluation(
        candidates=candidates,
        candidate_count=len(eligible),
        unanchored_count=len(eligible) - len(anchored),
    )
