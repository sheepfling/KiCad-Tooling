"""Synthetic shared Ethernet management peers with controlled return assignments."""

from __future__ import annotations

from collections.abc import Mapping

from kicad_tooling.hwrepo.models import ComponentContract, NetlistContract


def ethernet_management_peer_netlist(
    *,
    references: tuple[str, ...] = ("U1", "U2"),
    clock_nets: tuple[str, ...] | None = None,
    data_nets: tuple[str, ...] | None = None,
    reference_nets: tuple[str | None, ...] | None = None,
    symbols: Mapping[str, str] | None = None,
    dnp: tuple[str, ...] = (),
    incomplete_inventory: tuple[str, ...] = (),
    incomplete_reference_metadata: tuple[str, ...] = (),
) -> NetlistContract:
    """Create complete synthetic MDC/MDIO endpoints and named return pins."""
    count = len(references)
    if count < 1:
        raise ValueError("at least one synthetic Ethernet management endpoint is required")
    clock_nets = clock_nets or tuple("ETH_MDC" for _ in references)
    data_nets = data_nets or tuple("ETH_MDIO" for _ in references)
    reference_nets = reference_nets or tuple("GND" for _ in references)
    if any(len(items) != count for items in (clock_nets, data_nets, reference_nets)):
        raise ValueError("each synthetic endpoint needs management and return assignments")
    symbols = symbols or {
        reference: "Synthetic:EthernetMac" if index == 0 else "Synthetic:EthernetPhy"
        for index, reference in enumerate(references)
    }

    components = {
        reference: ComponentContract(
            value=f"Synthetic Ethernet endpoint {reference}",
            footprint="Synthetic:EthernetEndpoint",
        )
        for reference in references
    }
    nets: dict[str, list[str]] = {}
    functions: dict[str, str] = {}
    electrical_types: dict[str, str] = {}
    inventories: dict[str, tuple[str, ...]] = {}
    for index, reference in enumerate(references):
        pin_assignments = (
            ("1", "MDC", clock_nets[index]),
            ("2", "MDIO", data_nets[index]),
            ("3", "GND", reference_nets[index]),
            ("4", "VDD", "+3V3"),
        )
        for number, function, net in pin_assignments:
            pin = f"{reference}.{number}"
            functions[pin] = function
            electrical_types[pin] = "passive"
            if net is not None:
                nets.setdefault(net, []).append(pin)
        if reference not in incomplete_inventory:
            inventories[reference] = ("1", "2", "3", "4")

    for reference in incomplete_reference_metadata:
        functions.pop(f"{reference}.3", None)
        electrical_types.pop(f"{reference}.3", None)

    return NetlistContract(
        components=components,
        nets={name: tuple(pins) for name, pins in nets.items()},
        dnp_components=dnp,
        component_symbols=dict(symbols),
        component_pin_numbers=inventories,
        pin_functions=functions,
        pin_electrical_types=electrical_types,
    )
