"""Recognize unassigned UART/USART function pins with a connected channel peer."""

from __future__ import annotations

from dataclasses import dataclass

from .casefold_mapping_lookup import casefolded_unique_index
from .native_pin_evidence import reliable_native_pin_assignments
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import netlist_pin_net_assignments
from .serial_participants import serial_function_role_and_channel


@dataclass(frozen=True, slots=True)
class UnconnectedSerialFunctionPin:
    pin: str
    function: str
    role: str
    channel: str


def unconnected_serial_function_pins(
    observed: NetlistContract,
) -> tuple[UnconnectedSerialFunctionPin, ...]:
    """Return open serial pins only when the same component/channel has assigned evidence.

    Native UART/USART function aliases do not establish that a particular
    channel is used. Requiring another uniquely assigned member of the same
    component/channel avoids prompting for channels that are entirely unused.
    """
    assignments = netlist_pin_net_assignments(observed)
    reliable = reliable_native_pin_assignments(observed)
    inventories = {
        reference: {number.casefold() for number in numbers}
        for reference, numbers in casefolded_unique_index(observed.component_pin_numbers).items()
        if len({number.casefold() for number in numbers}) == len(numbers)
    }

    dnp_references = {reference.casefold() for reference in observed.dnp_components}
    component_references = set(casefolded_unique_index(observed.components))
    groups: dict[tuple[str, str], list[UnconnectedSerialFunctionPin]] = {}
    assigned_groups: set[tuple[str, str]] = set()
    for pin, function in observed.pin_functions.items():
        reference, separator, number = pin.rpartition(".")
        reference_key = reference.casefold()
        if (
            not separator
            or reference_key not in component_references
            or reference_key in dnp_references
            or number.casefold() not in inventories.get(reference_key, set())
        ):
            continue
        identity = serial_function_role_and_channel(function)
        if identity is None:
            continue
        role, channel = identity
        group = (reference_key, channel.casefold())
        row = UnconnectedSerialFunctionPin(
            pin=pin,
            function=function,
            role=role,
            channel=channel,
        )
        groups.setdefault(group, []).append(row)
        if pin.casefold() in reliable:
            assigned_groups.add(group)

    found = (
        row
        for group, rows in groups.items()
        if group in assigned_groups
        for row in rows
        if not assignments.get(row.pin.casefold())
    )
    return tuple(
        sorted(
            found,
            key=lambda item: (item.pin.casefold(), item.role, item.channel.casefold()),
        )
    )
