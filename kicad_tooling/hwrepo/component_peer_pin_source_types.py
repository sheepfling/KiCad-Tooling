"""Immutable source facts shared by component peer-pin scan and report routes."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PeerPinComponentIdentity:
    """Exact component identity facts for one assignment in a peer group."""

    reference: str
    symbol: str
    part_id: str | None
    value: str
    footprint: str


@dataclass(frozen=True, slots=True)
class PeerPinSharedAnchor:
    """One exact net assignment shared by every peer in a comparison group."""

    pins: tuple[str, ...]
    net: str

    def __post_init__(self) -> None:
        if len(self.pins) < 2 or len({pin.casefold() for pin in self.pins}) != len(self.pins):
            raise ValueError("Peer-pin anchors require unique pins from multiple peers")
        if self.pins != tuple(sorted(self.pins, key=lambda item: (item.casefold(), item))):
            raise ValueError("Peer-pin anchor pins must be ordered")
        if not self.net:
            raise ValueError("Peer-pin anchors require an exact net name")

    @property
    def display(self) -> str:
        """Render the existing evidence text from its typed native facts."""
        return " / ".join(self.pins) + f" -> {self.net}"
