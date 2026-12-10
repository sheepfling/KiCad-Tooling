"""Shared typed observations for generic connectors on two-wire bus pairs."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True, slots=True)
class TwoWireSignalIdentity:
    """A protocol-recognized SDA or SCL function and optional channel."""

    channel: str | None
    role: Literal["SDA", "SCL"]


@dataclass(frozen=True, slots=True)
class TwoWireEndpointPair:
    """One fitted IC endpoint with uniquely assigned SDA and SCL pins."""

    reference: str
    channel: str | None
    sda_pin: str
    sda_net: str
    scl_pin: str
    scl_net: str


@dataclass(frozen=True, slots=True)
class TwoWireGenericConnectorPair:
    """Generic connector contacts on one exact two-wire endpoint pair."""

    connector_reference: str
    connector_pin_count: int
    sda_connector_pins: tuple[str, ...]
    sda_connector_functions: tuple[str, ...]
    sda_net: str
    scl_connector_pins: tuple[str, ...]
    scl_connector_functions: tuple[str, ...]
    scl_net: str
    endpoint_pairs: tuple[TwoWireEndpointPair, ...]
