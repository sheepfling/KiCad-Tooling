"""Typed observations for generic connector contacts on I3C line pairs."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class I3cGenericEndpointPair:
    """One fitted IC with an exact native I3C SDA/SCL pin pair."""

    reference: str
    channel: str | None
    sda_pin: str
    sda_function: str
    sda_net: str
    scl_pin: str
    scl_function: str
    scl_net: str


@dataclass(frozen=True, slots=True)
class I3cGenericConnectorPair:
    """Generic connector contacts assigned to one recognized I3C bus pair."""

    connector_reference: str
    connector_pin_count: int
    sda_connector_pins: tuple[str, ...]
    sda_connector_functions: tuple[str, ...]
    sda_net: str
    scl_connector_pins: tuple[str, ...]
    scl_connector_functions: tuple[str, ...]
    scl_net: str
    endpoint_pairs: tuple[I3cGenericEndpointPair, ...]
