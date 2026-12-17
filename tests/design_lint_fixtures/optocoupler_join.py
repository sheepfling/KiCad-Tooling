"""Synthetic native metadata for single-channel optocoupler side joins."""

from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract


def optocoupler_netlist(*, joined=True):
    nets = {
        "INPUT_A": ("U1.1",),
        "INPUT_K": ("U1.2",),
        "OUTPUT_E": ("U1.3",),
        "OUTPUT_C": ("U1.4",),
    }
    if joined:
        nets["COMMON"] = (*nets.pop("INPUT_K"), *nets.pop("OUTPUT_E"))
    return NetlistContract(
        components={
            "U1": ComponentContract(value="Synthetic optocoupler", footprint="Synthetic:DIP")
        },
        component_symbols={"U1": "Isolator:PC817"},
        component_pin_numbers={"U1": ("1", "2", "3", "4")},
        pin_electrical_types={f"U1.{n}": "passive" for n in "1234"},
        nets=nets,
    )
