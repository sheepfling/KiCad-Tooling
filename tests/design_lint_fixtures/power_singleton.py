"""Synthetic native-contract inputs for power singleton review."""

from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract


def power_singleton_netlist(peers=()):
    refs = {"U1", *(pin.rpartition(".")[0] for pin in peers)}
    return NetlistContract(
        components={ref: ComponentContract(value="Synthetic", footprint="") for ref in refs},
        component_symbols={
            ref: "power:VCC" if ref.startswith("PWR") else "Synthetic:Device" for ref in refs
        },
        component_pin_numbers={ref: ("1",) for ref in refs},
        pin_electrical_types={"U1.1": "power_in"},
        nets={"RAIL": ("U1.1", *peers)},
    )
