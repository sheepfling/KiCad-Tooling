"""Synthetic exact-part connector peers with mismatched pin inventories."""

from __future__ import annotations

from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.connector_footprint_peer_support import peer_netlist


def inventory_variance_netlist(
    *,
    inventories: tuple[tuple[str, ...], tuple[str, ...]] = (("1", "2"), ("1",)),
    part_ids: tuple[str | None, str | None] = ("SYNTHETIC-PART-001", "SYNTHETIC-PART-001"),
    dnp: tuple[str, ...] = (),
    same_symbol: bool = False,
) -> NetlistContract:
    """Build two native-metadata peers whose symbol pin sets can be varied."""
    source = peer_netlist(
        assignments=(("GROUND", "GROUND"), ("SUPPLY", None)),
        functions=("GND", "VCC"),
        electrical_types=("passive", "power_in"),
        part_id=part_ids[0],
        dnp=dnp,
    )
    components = dict(source.components)
    components["J1"] = components["J1"].model_copy(update={"part_id": part_ids[0]})
    components["J2"] = components["J2"].model_copy(update={"part_id": part_ids[1]})
    symbols = dict(source.component_symbols)
    if same_symbol:
        symbols["J2"] = symbols["J1"]
    pin_numbers = {"J1": inventories[0], "J2": inventories[1]}

    def pin_is_in_inventory(pin: str) -> bool:
        reference, separator, number = pin.rpartition(".")
        return bool(
            separator
            and any(
                candidate.casefold() == number.casefold()
                for candidate in pin_numbers.get(reference, ())
            )
        )

    pin_functions = {
        pin: function for pin, function in source.pin_functions.items() if pin_is_in_inventory(pin)
    }
    pin_types = {
        pin: electrical_type
        for pin, electrical_type in source.pin_electrical_types.items()
        if pin_is_in_inventory(pin)
    }
    return source.model_copy(
        update={
            "components": components,
            "component_symbols": symbols,
            "component_pin_numbers": pin_numbers,
            "pin_functions": pin_functions,
            "pin_electrical_types": pin_types,
        }
    )
