"""Review split named power-input assignments across connector aliases."""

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
from .power_rails import explicit_voltage_rail_value

RULE_ID: Literal["connector.footprint_named_power_input_assignment_divergence"] = (
    "connector.footprint_named_power_input_assignment_divergence"
)
UNCLASSIFIED_VOLTAGE_RULE_ID: Literal[
    "connector.footprint_named_power_input_assignment_divergence_unanchored"
] = "connector.footprint_named_power_input_assignment_divergence_unanchored"


@dataclass(frozen=True, slots=True)
class NamedPowerInputDivergenceEvaluation:
    """Candidates and coverage counts for split named power-input contacts."""

    candidates: tuple[ConnectorFootprintNamedDivergenceCandidate, ...]
    candidate_count: int
    unanchored_count: int


def evaluate_footprint_named_power_input_assignment_divergence(
    scan: ConnectorFootprintPeerPinScan,
) -> NamedPowerInputDivergenceEvaluation:
    """Review explicit power-input contacts split across comparable connector aliases."""
    eligible = _eligible_named_power_input_divergences(scan)
    anchored = tuple(item for item in eligible if item.common_anchor_pin_numbers)
    candidates = tuple(
        connector_footprint_named_divergence_candidate(
            item,
            RULE_ID,
            subject=f"{item.value} [{item.footprint}] pin {item.pin_number} ({item.pin_function})",
            message=(
                "Fitted connectors with distinct native symbols share the same value, footprint, "
                "complete pin inventory, and matching per-pin metadata. This explicitly named "
                "power-input contact is assigned to different nets while a separate contact has "
                "one common assigned net. Review the approved pinout and intended power-domain "
                "separation; similarity does not prove the assignments are wrong or should be "
                "joined."
                + (
                    " The comparison is scoped to a source-reviewed peer-assignment group."
                    if item.peer_assignment_group is not None
                    else ""
                )
            ),
        )
        for item in anchored
    )
    return NamedPowerInputDivergenceEvaluation(
        candidates=candidates,
        candidate_count=len(eligible),
        unanchored_count=len(eligible) - len(anchored),
    )


def unanchored_general_power_input_divergence_candidates(
    scan: ConnectorFootprintPeerPinScan,
) -> tuple[ConnectorFootprintNamedDivergenceCandidate, ...]:
    """Review unanchored splits not classified by the focused voltage-label rules."""
    candidates = tuple(
        connector_footprint_named_divergence_candidate(
            item,
            UNCLASSIFIED_VOLTAGE_RULE_ID,
            subject=f"{item.value} [{item.footprint}] pin {item.pin_number} ({item.pin_function})",
            message=(
                "Fitted connector peers have matching native pin metadata and this explicitly named "
                "power-input contact is assigned to different exact nets without a common-net "
                "anchor. The current same-voltage and distinct-positive-voltage prompts do not "
                "classify this case. Review the approved pinout and intended source/domain "
                "separation; labels do not prove actual voltage or a required connection, and the "
                "nets should not be joined based on this heuristic."
                + (
                    " The comparison is scoped to a source-reviewed peer-assignment group."
                    if item.peer_assignment_group is not None
                    else ""
                )
            ),
        )
        for item in _eligible_named_power_input_divergences(scan)
        if not item.common_anchor_pin_numbers and _needs_general_power_input_review(item)
    )
    return tuple(
        sorted(
            candidates,
            key=lambda candidate: (
                candidate.subject.casefold(),
                tuple(candidate.evidence["assignments"]),
                tuple(candidate.evidence["symbols"]),
            ),
        )
    )


def _eligible_named_power_input_divergences(
    scan: ConnectorFootprintPeerPinScan,
) -> tuple[ConnectorFootprintPeerPinNamedDivergence, ...]:
    return tuple(
        item
        for item in scan.named_divergences
        if item.pin_electrical_type.strip().casefold() == "power_in"
        and not pin_function_is_generic(item.pin_function)
        and not is_named_supply_function(item.pin_function)
        and not is_return_function(item.pin_function)
        and len(item.assignments) >= 2
        and all(len(nets) == 1 for nets in item.assignments.values())
        and len({nets for nets in item.assignments.values()}) >= 2
    )


def _needs_general_power_input_review(
    item: ConnectorFootprintPeerPinNamedDivergence,
) -> bool:
    voltages = tuple(explicit_voltage_rail_value(nets[0]) for nets in item.assignments.values())
    if all(value is not None for value in voltages) and len(set(voltages)) == 1:
        return False
    if all(value is not None and value > 0 for value in voltages):
        return len(set(voltages)) < 2
    return True
