"""Typed native observations for generic Ethernet connector pair review."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class EthernetGenericEndpointPair:
    """One fitted IC's exact native Ethernet TX or RX pair assignment."""

    reference: str
    pair_role: str
    positive_pin: str
    positive_net: str
    negative_pin: str
    negative_net: str


@dataclass(frozen=True, slots=True)
class EthernetGenericConnectorPair:
    """Generic connector contacts assigned to one exact Ethernet pair."""

    connector_reference: str
    connector_pin_count: int
    pair_role: str
    positive_connector_pins: tuple[str, ...]
    positive_connector_functions: tuple[str, ...]
    positive_net: str
    negative_connector_pins: tuple[str, ...]
    negative_connector_functions: tuple[str, ...]
    negative_net: str
    endpoint_pairs: tuple[EthernetGenericEndpointPair, ...]
