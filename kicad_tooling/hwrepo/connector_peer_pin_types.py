"""Shared native electrical-type scope for generic connector peer pins."""

from __future__ import annotations

from collections.abc import Mapping

GENERIC_CONNECTOR_PEER_PIN_TYPES = frozenset(
    {"passive", "input", "output", "bidirectional", "tri_state", "open_collector", "open_emitter"}
)


def generic_connector_peer_pin_type(
    pin_keys: tuple[str, ...], electrical_types: Mapping[str, str]
) -> str | None:
    """Return one supported native pin type shared by all peer contacts."""
    types = {electrical_types.get(pin) for pin in pin_keys}
    if len(types) != 1:
        return None
    pin_type = next(iter(types))
    return pin_type if pin_type in GENERIC_CONNECTOR_PEER_PIN_TYPES else None
