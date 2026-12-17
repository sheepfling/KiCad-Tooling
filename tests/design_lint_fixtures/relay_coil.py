"""Synthetic relay and suppression diode connectivity."""

from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract


def relay_coil_netlist(*, diode=False):
    components = {"K1": ComponentContract(value="Synthetic relay", footprint="Synthetic:Relay")}
    symbols = {"K1": "Relay:Relay_SPDT"}
    inventory = {"K1": ("A1", "A2", "11", "12", "14")}
    functions = {}
    nets = {"COIL_HIGH": ("K1.A1",), "COIL_LOW": ("K1.A2",)}
    if diode:
        components["D1"] = ComponentContract(value="Synthetic diode", footprint="Synthetic:D")
        symbols["D1"] = "Device:D"
        inventory["D1"] = ("1", "2")
        functions.update({"D1.1": "K", "D1.2": "A"})
        nets.update({"COIL_HIGH": ("K1.A1", "D1.1"), "COIL_LOW": ("K1.A2", "D1.2")})
    return NetlistContract(
        components=components,
        component_symbols=symbols,
        component_pin_numbers=inventory,
        pin_functions=functions,
        nets=nets,
    )
