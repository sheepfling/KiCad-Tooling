"""Review unanchored connector power-input peers split across equal-voltage labels."""

from __future__ import annotations

from .connector_footprint_peer_pin_types import ConnectorFootprintPeerPinScan
from .connector_identity import is_return_function
from .design_lint_connector_footprint_candidate_evidence import (
    ConnectorFootprintSameVoltagePowerInputAssignment,
    ConnectorFootprintSameVoltagePowerInputCandidate,
    ConnectorFootprintSameVoltagePowerInputEvidence,
)
from .power_rails import explicit_voltage_rail_value

RULE_ID = "connector.footprint_same_voltage_power_input_unanchored"


def unanchored_same_voltage_power_input_candidates(
    scan: ConnectorFootprintPeerPinScan,
) -> tuple[ConnectorFootprintSameVoltagePowerInputCandidate, ...]:
    """Find comparable connector power-input pins split across equal-voltage rails.

    Explicit rail labels and matching native peer metadata are clues for review;
    they do not establish a common power domain or a requirement to join nets.
    """
    candidates: list[ConnectorFootprintSameVoltagePowerInputCandidate] = []
    for item in scan.named_divergences:
        if (
            item.pin_electrical_type.strip().casefold() != "power_in"
            or is_return_function(item.pin_function)
            or item.common_anchor_pin_numbers
            or len(item.assignments) < 2
            or any(len(nets) != 1 for nets in item.assignments.values())
        ):
            continue
        assignments = tuple(
            (pin, nets[0], explicit_voltage_rail_value(nets[0]))
            for pin, nets in item.assignments.items()
        )
        voltages = {voltage for _, _, voltage in assignments}
        net_names = {net for _, net, _ in assignments}
        if None in voltages or len(voltages) != 1 or len(net_names) < 2:
            continue
        source_assignments = tuple(
            ConnectorFootprintSameVoltagePowerInputAssignment(pin, net, assignment_voltage)
            for pin, net, assignment_voltage in assignments
            if assignment_voltage is not None
        )
        if len(source_assignments) != len(assignments):
            continue
        source_evidence = ConnectorFootprintSameVoltagePowerInputEvidence(
            scan=scan,
            finding=item,
            assignments=source_assignments,
        )
        candidates.append(
            ConnectorFootprintSameVoltagePowerInputCandidate.from_source_evidence(
                source_evidence,
                subject=(
                    f"{item.value} [{item.footprint}] pin {item.pin_number} ({item.pin_function})"
                ),
                message=(
                    "Fitted connector peers have matching native pin metadata and explicit "
                    "different net labels that indicate the same nominal voltage, without "
                    "another shared pin to anchor the comparison. Review whether separate "
                    "sources, filtering, or isolation are intentional; matching voltage labels "
                    "do not prove these domains should be joined."
                ),
            )
        )
    return tuple(candidates)
