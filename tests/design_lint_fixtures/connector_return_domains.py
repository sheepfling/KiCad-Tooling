"""Small native-netlist fixtures for cross-interface return-domain review."""

from __future__ import annotations

from collections.abc import Sequence

from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract

_CONNECTORS = (
    ("J1", "Synthetic USB", "Synthetic:USB", "Lint:USBPort"),
    ("J2", "Synthetic UART", "Synthetic:UART", "Lint:UARTPort"),
    ("J3", "Synthetic RS-485", "Synthetic:RS485", "Lint:RS485Port"),
)


def connector_return_domains(
    *,
    return_nets: Sequence[str] = ("USB_GND", "UART_0V", "RS485_RETURN"),
    shared_identity: bool = False,
    dnp: Sequence[str] = (),
    return_electrical_type: str = "passive",
    incomplete_inventory: str | None = None,
    split_first_connector: bool = False,
) -> NetlistContract:
    """Build three connector families with source-native return pin evidence."""
    if len(return_nets) != len(_CONNECTORS):
        raise ValueError("Synthetic connector fixtures require one return net per interface")
    components = {}
    symbols = {}
    pin_numbers = {}
    functions = {}
    electrical_types = {}
    nets: dict[str, list[str]] = {}
    for index, (reference, value, footprint, symbol) in enumerate(_CONNECTORS):
        if shared_identity:
            value, footprint = "Synthetic connector", "Synthetic:GenericPort"
        components[reference] = ComponentContract(value=value, footprint=footprint)
        symbols[reference] = symbol
        pin_numbers[reference] = ("2",) if reference == incomplete_inventory else ("1", "2")
        functions[f"{reference}.1"] = "GND"
        functions[f"{reference}.2"] = "GND" if split_first_connector and index == 0 else "SIGNAL"
        electrical_types[f"{reference}.1"] = return_electrical_type
        electrical_types[f"{reference}.2"] = "passive"
        if reference not in dnp:
            nets.setdefault(return_nets[index], []).append(f"{reference}.1")
            second_net = (
                f"{return_nets[index]}_SPLIT"
                if split_first_connector and index == 0
                else f"SIGNAL_{reference}"
            )
            nets.setdefault(second_net, []).append(f"{reference}.2")
    return NetlistContract(
        components=components,
        nets={name: tuple(pins) for name, pins in nets.items()},
        dnp_components=tuple(dnp),
        component_symbols=symbols,
        pin_functions=functions,
        pin_electrical_types=electrical_types,
        component_pin_numbers=pin_numbers,
    )
