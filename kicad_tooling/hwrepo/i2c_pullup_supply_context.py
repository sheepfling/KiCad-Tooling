"""Source-bound label context for open I2C pull-up voltage reviews."""

from __future__ import annotations

from .digital_peer_voltage_analysis import (
    nominal_voltage_from_net_name,
    pin_assignment_index,
    unambiguous_voltage_named_supply,
)
from .i2c_pullup_voltage_models import I2cPullupSupplyLabelContext
from .netlist_contract_models import NetlistContract


def i2c_pullup_supply_label_contexts(
    observed: NetlistContract,
    endpoint_pins: tuple[str, ...],
    pullup_rails: tuple[str, ...],
) -> tuple[I2cPullupSupplyLabelContext, ...]:
    """Retain explicit differing rail labels without asserting compatibility.

    Only complete native pin inventories, exact endpoint assignments, one
    unambiguous positive power-input rail, and explicit numeric rail-label
    tokens can contribute context. Names are presented as review clues only.
    """
    assignments = pin_assignment_index(observed)
    pullup_voltages = {rail: nominal_voltage_from_net_name(rail) for rail in pullup_rails}
    contexts: dict[tuple[str, str, str], I2cPullupSupplyLabelContext] = {}
    for endpoint_pin in endpoint_pins:
        reference = endpoint_pin.rsplit(".", 1)[0]
        supply = unambiguous_voltage_named_supply(reference, observed, assignments)
        if supply is None:
            continue
        for pullup_rail, pullup_voltage in pullup_voltages.items():
            if pullup_voltage is None or pullup_voltage == supply.voltage_v:
                continue
            context = I2cPullupSupplyLabelContext(
                endpoint_pin=endpoint_pin,
                supply_net=supply.net,
                pullup_rail=pullup_rail,
            )
            key = (
                context.endpoint_pin.casefold(),
                context.supply_net.casefold(),
                context.pullup_rail.casefold(),
            )
            contexts[key] = context
    return tuple(contexts[key] for key in sorted(contexts))
