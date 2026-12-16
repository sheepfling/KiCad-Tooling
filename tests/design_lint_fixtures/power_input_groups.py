"""Synthetic power-input group netlist."""

from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract


def power_input_group_netlist(peer=None):
    refs = ("U1", "U2") if peer is None else ("U1", "U2", "R1")
    return NetlistContract(
        components={ref: ComponentContract(value="Synthetic", footprint="") for ref in refs},
        component_symbols={ref: "Synthetic:Device" for ref in refs},
        component_pin_numbers={ref: ("1",) for ref in refs},
        pin_electrical_types={"U1.1": "power_in", "U2.1": "power_in"},
        nets={"RAIL": ("U1.1", "U2.1", *((peer,) if peer else ()))},
    )
