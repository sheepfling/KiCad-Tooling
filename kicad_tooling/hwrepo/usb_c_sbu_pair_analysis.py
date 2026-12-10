"""Discover fitted USB-C controller SBU role pairs from native netlists."""

from __future__ import annotations

from dataclasses import dataclass

from .bus_signal_roles import usb_c_sbu_role
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    netlist_pin_electrical_type_index,
    netlist_pin_net_index,
)
from .usb_peer_endpoint_analysis import IC_REFERENCE


@dataclass(frozen=True, slots=True)
class UsbCSbuRolePin:
    """One SBU role pin with its current native assignment and type."""

    pin: str
    function: str
    nets: frozenset[str]
    electrical_type: str


@dataclass(frozen=True, slots=True)
class UsbCSbuRolePair:
    """One uniquely recognized SBU1/SBU2 pair bound to a native netlist."""

    observed: NetlistContract
    netlist_sha256: Digest | None
    component: str
    sbu1: UsbCSbuRolePin
    sbu2: UsbCSbuRolePin
    has_out_of_inventory_role: bool


def usb_c_sbu_role_pairs(
    observed: NetlistContract,
    *,
    netlist_sha256: Digest | None = None,
) -> tuple[UsbCSbuRolePair, ...]:
    """Return unique fitted-controller SBU role pairs in stable source order.

    The pair scanner owns reference recognition, role uniqueness, native pin
    inventory matching, exact assignments, and normalized electrical types.
    Rule owners decide whether open, assigned, same-net, or other pair states
    are relevant to their individual predicate.
    """
    fitted = {
        reference.casefold(): reference
        for reference in observed.components
        if IC_REFERENCE.fullmatch(reference)
    }
    dnp = {reference.casefold() for reference in observed.dnp_components}
    inventories = {
        reference.casefold(): {str(number).casefold() for number in numbers}
        for reference, numbers in observed.component_pin_numbers.items()
    }
    assignments = netlist_pin_net_index(observed)
    electrical_types = netlist_pin_electrical_type_index(observed)
    roles: dict[str, dict[str, list[tuple[str, str]]]] = {}
    out_of_inventory: set[str] = set()

    for pin, function in observed.pin_functions.items():
        reference, separator, number = pin.rpartition(".")
        reference_key = reference.casefold()
        role = usb_c_sbu_role(function)
        if not separator or reference_key not in fitted or role is None:
            continue
        if number.casefold() not in inventories.get(reference_key, set()):
            out_of_inventory.add(reference_key)
            continue
        roles.setdefault(reference_key, {}).setdefault(role, []).append((pin, function))

    pairs: list[UsbCSbuRolePair] = []
    for reference_key, component_roles in sorted(roles.items()):
        if reference_key in dnp:
            continue
        sbu1 = component_roles.get("SBU1", ())
        sbu2 = component_roles.get("SBU2", ())
        if len(sbu1) != 1 or len(sbu2) != 1:
            continue
        sbu1_pin, sbu1_function = sbu1[0]
        sbu2_pin, sbu2_function = sbu2[0]
        pairs.append(
            UsbCSbuRolePair(
                observed=observed,
                netlist_sha256=netlist_sha256,
                component=fitted[reference_key],
                sbu1=UsbCSbuRolePin(
                    pin=sbu1_pin,
                    function=sbu1_function,
                    nets=frozenset(assignments.get(sbu1_pin.casefold(), frozenset())),
                    electrical_type=electrical_types.get(sbu1_pin.casefold(), "unknown"),
                ),
                sbu2=UsbCSbuRolePin(
                    pin=sbu2_pin,
                    function=sbu2_function,
                    nets=frozenset(assignments.get(sbu2_pin.casefold(), frozenset())),
                    electrical_type=electrical_types.get(sbu2_pin.casefold(), "unknown"),
                ),
                has_out_of_inventory_role=reference_key in out_of_inventory,
            )
        )
    return tuple(pairs)
