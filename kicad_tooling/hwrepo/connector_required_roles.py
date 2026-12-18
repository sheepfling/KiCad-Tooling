"""Check opt-in role completeness for mapped interface contacts."""

from collections.abc import Mapping

from .interface_catalog_models import InterfacePin


def unclassified_mapped_roles(
    mapped_numbers: set[str], interface_pins: Mapping[str, InterfacePin]
) -> tuple[str, ...]:
    """Return mapped catalog pin numbers without an explicit role."""
    return tuple(
        sorted(
            number
            for number in mapped_numbers & interface_pins.keys()
            if interface_pins[number].role is None
        )
    )
