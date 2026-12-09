"""Small native-netlist builders for synthetic I3C reference-review tests."""

from __future__ import annotations

from collections.abc import Mapping

from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.i2c_peer_reference_support import i2c_peer_netlist


def i3c_peer_netlist(
    *,
    reference_nets: Mapping[str, str] | None = None,
    signal_nets: Mapping[str, tuple[str, str]] | None = None,
    symbols: Mapping[str, str] | None = None,
    part_ids: Mapping[str, str] | None = None,
    dnp: tuple[str, ...] = (),
    incomplete_reference_types: tuple[str, ...] = (),
    shield_nets: Mapping[str, str] | None = None,
) -> NetlistContract:
    """Build exact I3C peer pin inventories without a product-specific design."""
    if reference_nets is None:
        reference_nets = {"U1": "GND_A", "U2": "GND_B"}
    if signal_nets is None:
        signal_nets = {reference: ("I3C_SDA", "I3C_SCL") for reference in reference_nets}
    source = i2c_peer_netlist(
        reference_nets=reference_nets,
        signal_nets=signal_nets,
        symbols=symbols,
        part_ids=part_ids,
        dnp=dnp,
        incomplete_reference_types=incomplete_reference_types,
        shield_nets=shield_nets,
    )
    return source.model_copy(
        update={
            "pin_functions": {
                pin: {"SDA": "I3C_SDA", "I2C_SCL": "I3C_SCL"}.get(function, function)
                for pin, function in source.pin_functions.items()
            },
            "nets": {
                net.replace("I2C_SDA", "I3C_SDA").replace("I2C_SCL", "I3C_SCL"): pins
                for net, pins in source.nets.items()
            },
        }
    )
