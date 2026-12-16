"""Synthetic native metadata for power input/output net comparisons."""

from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract


def power_input_output_netlist(*, shared=True):
    return NetlistContract(
        components={"U1": ComponentContract(value="Synthetic regulator", footprint="Synthetic:IC")},
        component_symbols={"U1": "Synthetic:Regulator"},
        component_pin_numbers={"U1": ("1", "2")},
        pin_functions={"U1.1": "VIN", "U1.2": "VOUT"},
        pin_electrical_types={"U1.1": "power_in", "U1.2": "power_out"},
        nets={"INPUT": ("U1.1", "U1.2")} if shared else {"INPUT": ("U1.1",), "OUTPUT": ("U1.2",)},
    )
