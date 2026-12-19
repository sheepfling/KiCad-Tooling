"""Collect native assignments for a scoped connector peer pin."""

from collections.abc import Mapping

from .netlist_pin_assignments import NetlistPinNetIndex


def peer_pin_assignments(
    references: tuple[str, ...],
    pin_number: str,
    displayed_numbers: Mapping[str, Mapping[str, str]],
    pin_nets: NetlistPinNetIndex,
) -> dict[str, tuple[str, ...]]:
    """Return deterministically ordered assignments for one peer pin number."""
    pins = (
        f"{reference}.{displayed_numbers[reference.casefold()][pin_number.casefold()]}"
        for reference in references
    )
    return {pin: tuple(sorted(pin_nets.get(pin.casefold(), ()))) for pin in pins}
