"""Review unanchored connector power-input peers split across equal-voltage labels."""

from __future__ import annotations

from .connector_footprint_peer_pin_types import ConnectorFootprintPeerPinScan
from .design_lint_connector_same_voltage_power_input_evidence import (
    ConnectorSameVoltagePowerInputCandidate,
    ConnectorSameVoltagePowerInputEvidence,
    same_voltage_power_input_nominal_voltage,
)

RULE_ID = "connector.footprint_same_voltage_power_input_unanchored"


def unanchored_same_voltage_power_input_candidates(
    scan: ConnectorFootprintPeerPinScan,
) -> tuple[ConnectorSameVoltagePowerInputCandidate, ...]:
    """Find comparable connector power-input pins split across equal-voltage rails.

    Explicit rail labels and matching native peer metadata are clues for review;
    they do not establish a common power domain or a requirement to join nets.
    """
    candidates: list[ConnectorSameVoltagePowerInputCandidate] = []
    for item in scan.named_divergences:
        voltage = same_voltage_power_input_nominal_voltage(item)
        if voltage is None:
            continue
        source_evidence = ConnectorSameVoltagePowerInputEvidence(
            divergence=item,
            nominal_voltage_v=voltage,
        )
        candidates.append(
            ConnectorSameVoltagePowerInputCandidate.from_source_evidence(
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
