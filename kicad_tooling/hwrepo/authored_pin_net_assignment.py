"""Shared record for project-authored pin-to-net expectations."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class AuthoredPinNetAssignment:
    """One authored pin/net relationship with its requirement provenance."""

    pin: str
    net: str
    source: str
