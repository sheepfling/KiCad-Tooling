"""Small synthetic native-netlist inputs for series-cell balancing review."""

from __future__ import annotations

from kicad_tooling.hwrepo.models import ComponentContract, NetlistContract


def series_capacitor_netlist(
    *,
    shunted_cells: tuple[str, ...] = (),
    values: tuple[str, str] = ("1F", "1F"),
    parallel: bool = False,
    branch: bool = False,
    cycle: bool = False,
    dnp: tuple[str, ...] = (),
    incomplete_cell: str | None = None,
    open_pin: str | None = None,
    alternate_symbol: str | None = None,
) -> NetlistContract:
    """Build a two-cell series motif with optional passive shunts and faults."""
    if sum((parallel, branch, cycle)) > 1:
        raise ValueError("parallel, branch, and cycle fixture modes are exclusive")
    second_cell_nets = ("PACK_NEG", "MID") if parallel else ("MID", "PACK_POS")
    cell_nets = [
        ("C1", "PACK_NEG", "MID"),
        ("C2", *second_cell_nets),
    ]
    if branch:
        cell_nets.append(("C3", "MID", "BRANCH_END"))
    elif cycle:
        cell_nets.append(("C3", "PACK_POS", "PACK_NEG"))
    components = {
        reference: ComponentContract(
            value=values[0] if reference == "C1" else values[1],
            footprint="Synthetic:RadialCapacitor",
        )
        for reference, _, _ in cell_nets
    }
    symbols = {reference: "Device:C" for reference, _, _ in cell_nets}
    if alternate_symbol is not None:
        symbols["C2"] = alternate_symbol
    pins: dict[str, tuple[str, ...]] = {reference: ("1", "2") for reference, _, _ in cell_nets}
    if incomplete_cell is not None:
        pins[incomplete_cell] = ("1",)
    nets: dict[str, list[str]] = {}
    for reference, first_net, second_net in cell_nets:
        for number, net in (("1", first_net), ("2", second_net)):
            pin = f"{reference}.{number}"
            if open_pin == pin:
                continue
            nets.setdefault(net, []).append(pin)

    for index, (reference, first_net, second_net) in enumerate(cell_nets, start=1):
        if reference not in shunted_cells:
            continue
        resistor = f"R{index}"
        components[resistor] = ComponentContract(value="1M", footprint="Synthetic:Resistor")
        symbols[resistor] = "Device:R"
        pins[resistor] = ("1", "2")
        nets.setdefault(first_net, []).append(f"{resistor}.1")
        nets.setdefault(second_net, []).append(f"{resistor}.2")

    return NetlistContract(
        components=components,
        nets={name: tuple(assignments) for name, assignments in nets.items() if assignments},
        dnp_components=dnp,
        component_symbols=symbols,
        component_pin_numbers=pins,
    )
