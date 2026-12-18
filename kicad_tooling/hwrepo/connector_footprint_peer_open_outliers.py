"""Construct typed open-contact evidence for connector footprint peers."""

from __future__ import annotations

from collections.abc import Mapping

from .connector_footprint_peer_pin_types import (
    SIGNAL_ELECTRICAL_TYPES,
    ConnectorFootprintPeerPinOpenOutlier,
)
from .connector_identity import (
    is_named_supply_function,
    is_return_function,
    pin_function_is_generic,
)

GENERIC_ALL_OPEN_PIN_TYPES = frozenset(
    {"passive", "input", "output", "bidirectional", "tri_state", "open_collector", "open_emitter"}
)
_NAMED_OPEN_PIN_TYPES = frozenset({"passive", "power_in", "power_out"}) | SIGNAL_ELECTRICAL_TYPES


def is_eligible_unanchored_peer_open(function: str, electrical_type: str) -> bool:
    """Recognize generic and explicit named contacts eligible for unanchored evidence."""
    pin_type = electrical_type.strip().casefold()
    if pin_function_is_generic(function):
        return pin_type in GENERIC_ALL_OPEN_PIN_TYPES
    return (
        pin_type in _NAMED_OPEN_PIN_TYPES
        and not is_named_supply_function(function)
        and not is_return_function(function)
    )


def connector_footprint_peer_open_outlier(
    *,
    footprint: str,
    value: str,
    pin_number: str,
    pin_function: str,
    pin_electrical_type: str,
    assignments: Mapping[str, tuple[str, ...]],
    symbols: tuple[str, ...],
    common_anchor_pin_numbers: tuple[str, ...],
    peer_assignment_group: str | None,
    peer_assignment_basis: tuple[str, ...],
) -> ConnectorFootprintPeerPinOpenOutlier:
    """Build one stable open-contact record from an already bounded peer scope."""
    return ConnectorFootprintPeerPinOpenOutlier(
        footprint=footprint,
        value=value,
        pin_number=pin_number,
        pin_function=pin_function,
        pin_electrical_type=pin_electrical_type,
        assignments=dict(assignments),
        open_pins=tuple(pin for pin, nets in assignments.items() if not nets),
        symbols=symbols,
        common_anchor_pin_numbers=common_anchor_pin_numbers,
        peer_assignment_group=peer_assignment_group,
        peer_assignment_basis=peer_assignment_basis,
    )


def is_named_passive_return(function: str, pin_type: str) -> bool:
    """Recognize a specific passive return without inferring a bond."""
    return (
        pin_type == "passive"
        and not pin_function_is_generic(function)
        and is_return_function(function)
        and not is_named_supply_function(function)
    )


def is_passive_return_open(
    function: str, pin_type: str, assigned_signatures: tuple[tuple[str, ...], ...]
) -> bool:
    """Recognize a named passive return with one shared assigned net."""
    return (
        len(set(assigned_signatures)) == 1
        and pin_type == "passive"
        and not pin_function_is_generic(function)
        and is_return_function(function)
        and not is_named_supply_function(function)
    )


def is_eligible_unanchored_open_record(
    function: str, pin_type: str, assignments: Mapping[str, tuple[str, ...]]
) -> bool:
    """Include bounded passive returns alongside other eligible unanchored contacts."""
    return is_eligible_unanchored_peer_open(function, pin_type) or is_passive_return_open(
        function, pin_type, tuple(nets for nets in assignments.values() if nets)
    )
