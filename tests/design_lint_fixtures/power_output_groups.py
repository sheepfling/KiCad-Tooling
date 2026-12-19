"""Synthetic independent power-output netlists."""

from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract


def power_output_netlist(*, shared: bool = True) -> NetlistContract:
    return NetlistContract(
        components={
            ref: ComponentContract(value="Synthetic", footprint="") for ref in ("U1", "U2")
        },
        component_symbols={"U1": "Synthetic:Source", "U2": "Synthetic:Source"},
        component_pin_numbers={"U1": ("1",), "U2": ("1",)},
        pin_electrical_types={"U1.1": "power_out", "U2.1": "power_out"},
        nets={"RAIL": ("U1.1", "U2.1")} if shared else {"A": ("U1.1",), "B": ("U2.1",)},
    )


def supply_signal_netlist(*, shared: bool = True):
    source = power_output_netlist(shared=shared)
    return source.model_copy(
        update={
            "component_symbols": {"U1": "Synthetic:Load", "U2": "Synthetic:Driver"},
            "pin_functions": {"U1.1": "VDD", "U2.1": "GPIO"},
            "pin_electrical_types": {"U1.1": "power_in", "U2.1": "output"},
        }
    )
