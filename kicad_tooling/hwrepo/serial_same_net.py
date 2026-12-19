"""Review fitted serial TX/RX pin pairs that share one schematic net."""

from __future__ import annotations

from .design_lint_serial_same_net_candidate_evidence import (
    SerialTxRxEndpoint,
    SerialTxRxSameNetCandidate,
    SerialTxRxSameNetFindingEvidence,
    serial_tx_rx_channel_label,
)
from .design_lint_types import Candidate
from .native_pin_evidence import reliable_native_pin_assignments
from .netlist_contract_models import NetlistContract
from .serial_participants import serial_function_role_and_channel


def serial_tx_rx_same_net_candidates(observed: NetlistContract) -> tuple[Candidate, ...]:
    """Find one unambiguous same-component TX/RX pair on the same native net."""
    fitted = {reference.casefold(): reference for reference in observed.components}
    dnp = {reference.casefold() for reference in observed.dnp_components}
    reliable = reliable_native_pin_assignments(observed)
    by_endpoint: dict[tuple[str, str], dict[str, list[tuple[str, str]]]] = {}
    for pin, function in observed.pin_functions.items():
        reference, separator, _number = pin.rpartition(".")
        reference_key = reference.casefold()
        if not separator or reference_key not in fitted or reference_key in dnp:
            continue
        assignment = reliable.get(pin.casefold())
        if assignment is None:
            continue
        role_channel = serial_function_role_and_channel(function)
        if role_channel is None:
            continue
        role, channel = role_channel
        by_endpoint.setdefault((reference_key, channel), {}).setdefault(role, []).append(
            (pin, assignment)
        )

    findings: list[Candidate] = []
    for (reference_key, channel), roles in sorted(by_endpoint.items()):
        transmitters = sorted(set(roles.get("tx", ())))
        receivers = sorted(set(roles.get("rx", ())))
        if len(transmitters) != 1 or len(receivers) != 1:
            continue
        tx_pin, tx_net = transmitters[0]
        rx_pin, rx_net = receivers[0]
        if tx_net != rx_net:
            continue

        reference = fitted[reference_key]
        channel_label = serial_tx_rx_channel_label(channel)
        source_evidence = SerialTxRxSameNetFindingEvidence(
            observed=observed,
            reference=reference,
            channel=channel,
            tx=SerialTxRxEndpoint(pin=tx_pin, function=observed.pin_functions[tx_pin]),
            rx=SerialTxRxEndpoint(pin=rx_pin, function=observed.pin_functions[rx_pin]),
            net=tx_net,
        )
        findings.append(
            SerialTxRxSameNetCandidate.from_source_evidence(
                source_evidence,
                subject=f"{reference}: {channel_label} TX/RX share {tx_net}",
                message=(
                    f"The native {channel_label} transmit pin {tx_pin} and receive pin {rx_pin} "
                    f"on {reference} share one schematic net ({tx_net}). Review whether this "
                    "is an intentional single-wire or loopback topology, or a pin-assignment "
                    "mistake. The netlist does not establish which topology was intended."
                ),
            )
        )
    return tuple(findings)
