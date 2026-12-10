"""Typed evidence for generic connector contacts on debug access signals."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DebugEndpointPair:
    """One exact SWD or JTAG signal pair on a fitted IC endpoint."""

    reference: str
    mode: str
    first_role: str
    first_pin: str
    first_net: str
    second_role: str
    second_pin: str
    second_net: str


@dataclass(frozen=True, slots=True)
class DebugGenericConnectorPair:
    """Generic connector contacts on both nets of an exact debug signal pair."""

    connector_reference: str
    connector_pin_count: int
    nets: tuple[str, str]
    connector_pins_by_net: tuple[tuple[str, tuple[str, ...]], ...]
    connector_functions_by_net: tuple[tuple[str, tuple[str, ...]], ...]
    endpoint_pairs: tuple[DebugEndpointPair, ...]
