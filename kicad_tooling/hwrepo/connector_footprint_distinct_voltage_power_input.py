"""Review unanchored connector power-input peers on different explicit rails."""

from __future__ import annotations

from typing import Literal

from .connector_footprint_peer_pin_types import ConnectorFootprintPeerPinScan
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

RULE_ID: Literal["connector.footprint_distinct_voltage_power_input_unanchored"] = (
    "connector.footprint_distinct_voltage_power_input_unanchored"
)


def unanchored_distinct_voltage_power_input_candidates(
    scan: ConnectorFootprintPeerPinScan,
) -> tuple[ConnectorFootprintNamedDivergenceCandidate, ...]:
    """Review comparable connector power inputs assigned to different explicit voltages.

    Voltage labels are review context only. They do not establish actual voltage,
    common identity, or a requirement to join peer nets.
    """
    candidates: list[ConnectorFootprintNamedDivergenceCandidate] = []
    for item in scan.named_divergences:
        if (
            item.pin_electrical_type.strip().casefold() != "power_in"
            or pin_function_is_generic(item.pin_function)
            or is_named_supply_function(item.pin_function)
            or is_return_function(item.pin_function)
            or item.common_anchor_pin_numbers
            or len(item.assignments) < 2
            or any(len(nets) != 1 for nets in item.assignments.values())
        ):
            continue
        voltages = tuple(explicit_voltage_rail_value(nets[0]) for nets in item.assignments.values())
        positive_voltages = tuple(value for value in voltages if value is not None and value > 0)
        if len(positive_voltages) != len(voltages) or len(set(positive_voltages)) < 2:
            continue
        candidates.append(
            connector_footprint_named_divergence_candidate(
                item,
                RULE_ID,
                subject=f"{item.value} [{item.footprint}] pin {item.pin_number} ({item.pin_function})",
                message=(
                    "Fitted connector peers have matching native pin metadata and this explicit "
                    "power-input contact is assigned to separate net labels with different "
                    "supported positive nominal voltages, without another shared pin to anchor "
                    "the comparison. Review whether the different input voltages and sources "
                    "are intentional; label values do not establish actual voltage or a required "
                    "connection. The rails should not be joined based on this heuristic."
                    + (
                        " The comparison is scoped to a source-reviewed peer-assignment group."
                        if item.peer_assignment_group is not None
                        else ""
                    )
                ),
            )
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
