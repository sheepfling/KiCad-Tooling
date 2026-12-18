"""Reconcile mandatory exact assignments through authored pin relationships."""

from collections.abc import Mapping

from .pin_connectivity_models import PinConnectivityAnalysis
from .pin_relationship_closure import validate_pin_relationship_closure


def validate_combined_pin_closure(
    relationships: PinConnectivityAnalysis, sources: tuple[Mapping[str, str], ...]
) -> None:
    """Check all mandatory assignments together, preserving exact net names."""
    combined: dict[str, str] = {}
    for source in sources:
        for pin, net in source.items():
            key = pin.casefold()
            if key in combined and combined[key] != net:
                raise ValueError(f"Combined pin assignments conflict for {pin!r}")
            combined[key] = net
    validate_pin_relationship_closure(relationships.rules, combined)
