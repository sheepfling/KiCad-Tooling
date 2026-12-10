"""Shared typed source facts for component peer-pin report routes."""

from __future__ import annotations

from .model_primitives import NonEmptyText, Reference, StrictModel


def peer_symbols_match_casefolded_identity(identity: str, symbols: tuple[str, ...]) -> bool:
    """Match every retained symbol to the scanner's case-folded peer key."""
    identity_key = identity.casefold()
    return bool(symbols) and all(symbol.casefold() == identity_key for symbol in symbols)


class ComponentPeerPinIdentitySource(StrictModel):
    """Exact native identity fields for one component in a peer comparison."""

    reference: Reference
    symbol: NonEmptyText
    part_id: str | None
    value: str
    footprint: str
