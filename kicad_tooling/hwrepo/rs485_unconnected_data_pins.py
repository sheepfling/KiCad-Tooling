"""Review open RS-485 D/DI or R/RO pins beside an assigned counterpart."""

from __future__ import annotations

from .design_lint_rs485_unconnected_candidate_evidence import (
    Rs485UnconnectedDataPinCandidate,
    Rs485UnconnectedDataPinEvidence,
)
from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract
from .rs485_data_functions import rs485_data_pin_role
from .rs485_unconnected_pin_inventory import (
    Rs485PinFunction,
    rs485_transceiver_pin_inventories,
)

RULE_ID = "bus.rs485_unconnected_data_pin"


def rs485_unconnected_data_pin_candidates(observed: NetlistContract) -> tuple[Candidate, ...]:
    """Prompt when one explicit RS-485 data role is open beside an assigned role.

    This defaults to a project-configurable review clue because a transceiver
    may intentionally be used in a one-way mode. Complete native pin metadata,
    an explicit device identity, and unique assignments keep the inference
    narrow; none of them proves the interface is required or used.
    """
    findings: list[Candidate] = []
    for inventory in rs485_transceiver_pin_inventories(observed):
        role_pins: dict[str, list[Rs485PinFunction]] = {"tx": [], "rx": []}
        for pin_function in inventory.pin_functions:
            role = rs485_data_pin_role(pin_function.function)
            if role is not None:
                role_pins[role].append(pin_function)
        if len(role_pins["tx"]) != 1 or len(role_pins["rx"]) != 1:
            continue

        tx_pin = role_pins["tx"][0]
        rx_pin = role_pins["rx"][0]
        pair = inventory.one_sided_open_pair(tx_pin, rx_pin)
        if pair is None:
            continue
        evidence = Rs485UnconnectedDataPinEvidence.from_pair(pair)
        findings.append(
            Rs485UnconnectedDataPinCandidate.from_source_evidence(
                evidence,
                subject=f"{pair.open_pin.pin}: {pair.open_pin.function}",
                message=(
                    f"This RS-485 {evidence.open_role} pin has no net assignment while its paired "
                    f"{evidence.paired_role} pin {pair.paired_pin.pin} is assigned to "
                    f"{pair.paired_net}. Review whether one-way operation is intentional or a "
                    "connection is missing; pin functions do not establish interface use or PCB "
                    "routing."
                ),
            )
        )
    return tuple(findings)
