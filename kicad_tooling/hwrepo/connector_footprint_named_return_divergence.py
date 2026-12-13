"""Review split named return pins across connector footprint peers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .connector_footprint_peer_pin_types import (
    ConnectorFootprintPeerPinNamedDivergence,
    ConnectorFootprintPeerPinScan,
)
from .connector_identity import (
    is_named_supply_function,
    is_return_function,
    pin_function_is_generic,
)
from .design_lint_connector_footprint_named_divergence_evidence import (
    ConnectorFootprintNamedDivergenceCandidate,
    connector_footprint_named_divergence_candidate,
)

RULE_ID: Literal["connector.footprint_named_return_assignment_divergence"] = (
    "connector.footprint_named_return_assignment_divergence"
)


@dataclass(frozen=True, slots=True)
class NamedReturnDivergenceEvaluation:
    """Review candidates and eligible return-pin splits from one source scan."""

    candidates: tuple[ConnectorFootprintNamedDivergenceCandidate, ...]
    candidate_count: int
    unanchored_count: int


def evaluate_footprint_named_return_assignment_divergence(
    scan: ConnectorFootprintPeerPinScan,
) -> NamedReturnDivergenceEvaluation:
    """Review explicit passive return pins split across comparable peers."""
    eligible = named_return_divergence_records(scan)
    candidates = tuple(
        connector_footprint_named_divergence_candidate(
            item,
            RULE_ID,
            subject=f"{item.value} [{item.footprint}] pin {item.pin_number} ({item.pin_function})",
            message=(
                "Fitted connectors with distinct native symbols share the same value, footprint, "
                "complete pin inventory, and matching per-pin metadata. This explicitly named "
                "passive return contact is assigned to different exact nets across the peer group, "
                "Review the approved connector pinout and intended return-domain or isolation "
                "boundaries; peer similarity does not prove the nets should be joined or that a "
                "connection is missing."
                + (
                    " The comparison is scoped to a source-reviewed peer-assignment group."
                    if item.peer_assignment_group is not None
                    else ""
                )
            ),
        )
        for item in eligible
    )
    return NamedReturnDivergenceEvaluation(
        candidates=candidates,
        candidate_count=len(eligible),
        unanchored_count=sum(not item.common_anchor_pin_numbers for item in eligible),
    )


def named_return_divergence_records(
    scan: ConnectorFootprintPeerPinScan,
) -> tuple[ConnectorFootprintPeerPinNamedDivergence, ...]:
    """Return exact passive-return splits, excluding opens and ambiguous assignments."""
    return tuple(
        item
        for item in scan.named_divergences
        if item.pin_electrical_type.strip().casefold() == "passive"
        and is_return_function(item.pin_function)
        and not is_named_supply_function(item.pin_function)
        and not pin_function_is_generic(item.pin_function)
        and len(item.assignments) >= 2
        and all(len(nets) == 1 for nets in item.assignments.values())
        and len(set(item.assignments.values())) >= 2
    )
