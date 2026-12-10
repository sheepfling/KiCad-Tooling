"""Shared interpretation of explicit return-like pin functions and pin types."""

from __future__ import annotations

import re
from collections.abc import Mapping
from collections.abc import Set as AbstractSet
from dataclasses import dataclass

from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    NetlistPinElectricalTypeIndex,
    NetlistPinFunctionIndex,
    netlist_pin_electrical_type_index,
    netlist_pin_function_index,
)
from .return_nets import is_return_like_net_name

_NON_SIGNAL_REFERENCE = re.compile(
    r"(?:^|[^A-Z0-9])(?:CHASSIS|SHIELD|FRAME|PE)(?:$|[^A-Z0-9])",
    re.IGNORECASE,
)
_RETURN_FUNCTION_SUFFIX = re.compile(r"\d+$")
_EXTENDED_RETURN_FUNCTIONS = frozenset({"gnda", "gndd", "gndp", "vssa", "vssd", "vssp"})


@dataclass(frozen=True, slots=True)
class PeerReferencePinAssignment:
    """One assigned return-like pin from a complete native inventory."""

    pin: str
    function: str
    electrical_type: str
    net: str


@dataclass(frozen=True, slots=True)
class PeerReferenceAssignments:
    """Return-pin assignments and their single-domain result when available."""

    net: str | None
    pins: tuple[PeerReferencePinAssignment, ...]


def is_explicit_reference_pin_function(function: str) -> bool:
    """Recognize a bounded return-like pin function while excluding chassis roles."""
    normalized = _RETURN_FUNCTION_SUFFIX.sub("", function.strip())
    compact = re.sub(r"[^a-z0-9]", "", normalized.casefold())
    return not _NON_SIGNAL_REFERENCE.search(normalized) and (
        compact in _EXTENDED_RETURN_FUNCTIONS or is_return_like_net_name(normalized)
    )


def _supported_reference_pin_type(function: str, electrical_type: str) -> bool:
    if electrical_type in {"passive", "power_in"}:
        return True
    return electrical_type == "unspecified" and is_explicit_reference_pin_function(function)


def peer_reference_assignments(
    reference: str,
    observed: NetlistContract,
    pin_nets: Mapping[str, AbstractSet[str]],
    pin_numbers: tuple[str, ...],
    *,
    functions_by_pin_key: NetlistPinFunctionIndex | None = None,
    electrical_types_by_pin_key: NetlistPinElectricalTypeIndex | None = None,
) -> PeerReferenceAssignments:
    """Resolve explicit return pins from complete native pin metadata.

    A split assignment is preserved in ``pins`` while ``net`` remains unknown.
    Missing inventory metadata, ambiguous assignments, named shield/chassis
    pins, and return pins with unsupported electrical types cannot establish a
    reference domain. An ``unspecified`` type is accepted only with an explicit
    bounded return-like function; it remains visible in the evidence.
    """
    if not pin_numbers:
        return PeerReferenceAssignments(net=None, pins=())
    functions = (
        functions_by_pin_key
        if functions_by_pin_key is not None
        else netlist_pin_function_index(observed)
    )
    electrical_types = (
        electrical_types_by_pin_key
        if electrical_types_by_pin_key is not None
        else netlist_pin_electrical_type_index(observed)
    )
    assignments: list[PeerReferencePinAssignment] = []
    for number in pin_numbers:
        pin = f"{reference}.{number}"
        pin_key = pin.casefold()
        function = functions.get(pin_key)
        electrical_type = electrical_types.get(pin_key)
        if function is None or electrical_type is None:
            return PeerReferenceAssignments(net=None, pins=())
        if not is_explicit_reference_pin_function(function):
            continue
        if not _supported_reference_pin_type(function, electrical_type):
            return PeerReferenceAssignments(net=None, pins=())
        nets = pin_nets.get(pin_key, set())
        if len(nets) != 1:
            return PeerReferenceAssignments(net=None, pins=())
        assignments.append(
            PeerReferencePinAssignment(
                pin=pin,
                function=function,
                electrical_type=electrical_type,
                net=next(iter(nets)),
            )
        )
    if not assignments:
        return PeerReferenceAssignments(net=None, pins=())
    ordered = tuple(sorted(assignments, key=lambda item: item.pin.casefold()))
    reference_nets = {item.net.casefold() for item in ordered}
    reference_net = ordered[0].net if len(reference_nets) == 1 else None
    return PeerReferenceAssignments(net=reference_net, pins=ordered)
