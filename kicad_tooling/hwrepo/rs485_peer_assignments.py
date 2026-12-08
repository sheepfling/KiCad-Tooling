"""Review asymmetric A/B assignments across explicit RS-485 transceivers."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal, cast

from .bus_pair_peer_assignments import (
    BusPairAssignment,
    shared_line_assignment_divergences,
)
from .netlist_contract_models import NetlistContract
from .rs485_data_functions import explicit_rs485_transceiver_identity
from .rs485_line_functions import rs485_bus_line_role

_TRANSCEIVER_REFERENCE = re.compile(r"^(?:U|IC)[0-9]+$", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class Rs485PeerAssignmentDivergence:
    """Complete RS-485 A/B peers that share one line but split the other."""

    shared_role: Literal["A", "B"]
    shared_net: str
    complementary_role: Literal["A", "B"]
    complementary_nets: tuple[str, ...]
    participants: tuple[str, ...]


def rs485_peer_assignment_divergences(
    observed: NetlistContract,
) -> tuple[Rs485PeerAssignmentDivergence, ...]:
    """Find fitted, explicitly identified transceivers with asymmetric A/B nets.

    Exact A/B function names and a bounded RS-485 symbol or value identity are
    discovery evidence only. A shared line does not prove that the transceivers
    belong to one bus or that their complementary lines must be common.
    """
    nets_by_pin: dict[str, set[str]] = {}
    for net, pins in observed.nets.items():
        for pin in pins:
            nets_by_pin.setdefault(pin.casefold(), set()).add(net)

    dnp = {reference.casefold() for reference in observed.dnp_components}
    symbols = {reference.casefold(): reference for reference in observed.component_symbols}
    pins_by_component: dict[str, dict[str, list[str]]] = {}
    for pin, function in observed.pin_functions.items():
        reference, separator, _number = pin.rpartition(".")
        if (
            not separator
            or not _TRANSCEIVER_REFERENCE.fullmatch(reference)
            or reference.casefold() not in symbols
            or reference.casefold() in dnp
        ):
            continue
        role = rs485_bus_line_role(function)
        if role is not None:
            pins_by_component.setdefault(reference.casefold(), {}).setdefault(role, []).append(pin)

    assignments: list[BusPairAssignment] = []
    for reference_key, roles in sorted(pins_by_component.items()):
        reference = symbols[reference_key]
        if explicit_rs485_transceiver_identity(observed, reference) is None:
            continue
        if len(roles.get("a", ())) != 1 or len(roles.get("b", ())) != 1:
            continue
        pin_a = roles["a"][0]
        pin_b = roles["b"][0]
        nets_a = nets_by_pin.get(pin_a.casefold(), set())
        nets_b = nets_by_pin.get(pin_b.casefold(), set())
        if len(nets_a) != 1 or len(nets_b) != 1:
            continue
        net_a = next(iter(nets_a))
        net_b = next(iter(nets_b))
        if net_a == net_b:
            continue
        assignments.append(
            BusPairAssignment(
                reference=reference,
                first_pin=pin_a,
                first_role="A",
                first_net=net_a,
                second_pin=pin_b,
                second_role="B",
                second_net=net_b,
            )
        )

    return tuple(
        Rs485PeerAssignmentDivergence(
            shared_role=cast(Literal["A", "B"], item.shared_role),
            shared_net=item.shared_net,
            complementary_role=cast(Literal["A", "B"], item.complementary_role),
            complementary_nets=item.complementary_nets,
            participants=item.participants,
        )
        for item in shared_line_assignment_divergences(tuple(assignments))
    )
