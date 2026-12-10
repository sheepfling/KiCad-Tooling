"""Shared type aliases for connector peer-pin source evidence."""

from __future__ import annotations

from typing import Literal

ConnectorPeerPinIdentityBasis = Literal["exact_symbol", "part_id"]
ConnectorGenericPeerPinElectricalType = Literal[
    "passive",
    "input",
    "output",
    "bidirectional",
    "tri_state",
    "open_collector",
    "open_emitter",
]
ConnectorReviewedPinRole = Literal["signal", "return", "supply", "shield", "other"]
