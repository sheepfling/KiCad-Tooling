"""Review a one-sided open RS-485 A/B bus-line pair."""

from __future__ import annotations

from .design_lint_rs485_unconnected_candidate_evidence import (
    Rs485UnconnectedLinePinCandidate,
    Rs485UnconnectedLinePinEvidence,
)
from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract
from .rs485_line_functions import rs485_bus_line_role
from .rs485_unconnected_pin_inventory import (
    Rs485PinFunction,
    rs485_transceiver_pin_inventories,
)

RULE_ID = "bus.rs485_unconnected_line_pin"


def rs485_unconnected_line_pin_candidates(observed: NetlistContract) -> tuple[Candidate, ...]:
    """Prompt when one exact A/B function is open beside its assigned mate."""
    findings: list[Candidate] = []
    for inventory in rs485_transceiver_pin_inventories(observed):
        role_pins: dict[str, list[Rs485PinFunction]] = {"a": [], "b": []}
        for pin_function in inventory.pin_functions:
            role = rs485_bus_line_role(pin_function.function)
            if role is not None:
                role_pins[role].append(pin_function)
        if len(role_pins["a"]) != 1 or len(role_pins["b"]) != 1:
            continue

        a_pin = role_pins["a"][0]
        b_pin = role_pins["b"][0]
        pair = inventory.one_sided_open_pair(a_pin, b_pin)
        if pair is None:
            continue
        evidence = Rs485UnconnectedLinePinEvidence.from_pair(pair)
        role = evidence.open_role
        findings.append(
            Rs485UnconnectedLinePinCandidate.from_source_evidence(
                evidence,
                subject=(f"{pair.open_pin.pin}: RS-485 {role.upper()} bus-line function is open"),
                message=(
                    f"This explicitly identified RS-485 {role.upper()} bus-line pin is unassigned "
                    f"while its paired {pair.paired_pin.function} pin {pair.paired_pin.pin} has "
                    f"one assignment to {pair.paired_net}. Review whether the partial pair is "
                    "intentional or a connection is missing; identity and pin names do not "
                    "establish interface use or PCB routing."
                ),
            )
        )
    return tuple(sorted(findings, key=lambda item: (item.subject.casefold(), item.subject)))
