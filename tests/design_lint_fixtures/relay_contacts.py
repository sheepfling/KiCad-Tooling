"""Synthetic SPDT contact assignments."""

from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract


def relay_contact_netlist(*, bypass=True):
    return NetlistContract(
        components={"K1": ComponentContract(value="Synthetic relay", footprint="Synthetic:Relay")},
        component_symbols={"K1": "Relay:Relay_SPDT"},
        component_pin_numbers={"K1": ("A1", "A2", "11", "12", "14")},
        nets={"COMMON": ("K1.11", "K1.14"), "NC": ("K1.12",)}
        if bypass
        else {"COMMON": ("K1.11",), "NC": ("K1.12",), "NO": ("K1.14",)},
    )
