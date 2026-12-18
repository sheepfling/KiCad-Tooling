"""Validate shared component identities across authored direct power rails."""

from collections.abc import Iterable
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .power_connectivity_models import PowerConnectivityRailRequirement


def validate_direct_power_identities(rails: Iterable["PowerConnectivityRailRequirement"]) -> None:
    """A component may serve multiple rails but has one symbol and footprint."""
    identities: dict[str, tuple[str, str]] = {}
    for rail in rails:
        endpoints = (
            *(endpoint for group in rail.source_groups for endpoint in group.endpoints),
            *(endpoint for load in rail.loads for endpoint in load.endpoints),
        )
        for endpoint in endpoints:
            key = endpoint.reference.casefold()
            identity = (endpoint.symbol, endpoint.footprint)
            previous = identities.setdefault(key, identity)
            if previous != identity:
                raise ValueError(
                    f"Direct power endpoints conflict on {endpoint.reference} symbol or footprint"
                )
