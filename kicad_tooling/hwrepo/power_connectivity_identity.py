"""Validate shared component identities across authored direct power rails."""

from collections.abc import Iterable
from typing import TYPE_CHECKING

from .power_signature_inventory import validate_power_signature_inventory

if TYPE_CHECKING:
    from .power_connectivity_models import PowerConnectivityRailRequirement


def validate_direct_power_identities(rails: Iterable["PowerConnectivityRailRequirement"]) -> None:
    """A component may serve multiple rails but has one symbol and footprint."""
    rails = tuple(rails)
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

    validate_power_signature_inventory(
        (signature.pin, signature.function, signature.electrical_type)
        for rail in rails
        for endpoint in (
            *(item for group in rail.source_groups for item in group.endpoints),
            *(item for load in rail.loads for item in load.endpoints),
        )
        for signature in endpoint.pin_signatures
    )
