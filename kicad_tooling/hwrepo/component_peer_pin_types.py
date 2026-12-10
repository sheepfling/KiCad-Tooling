"""Shared generic component-peer pin rule identifiers and scan policies."""

from __future__ import annotations

from typing import Literal

ComponentPeerOpenRuleId = Literal[
    "component.generic_peer_pin_all_open",
    "component.generic_peer_pin_mixed_open",
]
GENERIC_COMPONENT_PEER_OPEN_RULE_IDS: frozenset[ComponentPeerOpenRuleId] = frozenset(
    {
        "component.generic_peer_pin_all_open",
        "component.generic_peer_pin_mixed_open",
    }
)

GENERIC_COMPONENT_PIN_TYPES = frozenset(
    {
        "passive",
        "input",
        "output",
        "bidirectional",
        "tri_state",
        "open_collector",
        "open_emitter",
    }
)
GENERIC_COMPONENT_MIXED_PIN_TYPES = frozenset(
    {"passive", "tri_state", "open_collector", "open_emitter"}
)
