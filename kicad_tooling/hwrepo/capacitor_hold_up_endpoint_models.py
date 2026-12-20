"""Validate paired hold-up load terminal declarations."""

from .native_pin_identity import native_pin_key
from .power_path_models import PowerPathEndpointRequirement


def validate_hold_up_return(
    load: PowerPathEndpointRequirement | None, return_pin: PowerPathEndpointRequirement | None
) -> None:
    """A declared return must identify the same load on a distinct net."""
    if return_pin is None:
        return
    if (
        load is None
        or return_pin.role != "endpoint"
        or load.reference.casefold() != return_pin.reference.casefold()
        or load.symbol != return_pin.symbol
        or load.footprint != return_pin.footprint
        or load.part_id != return_pin.part_id
        or native_pin_key(load.pin) == native_pin_key(return_pin.pin)
        or load.net == return_pin.net
    ):
        raise ValueError("Hold-up return requires matching load identity and distinct pin and net")
