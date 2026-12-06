"""Synthetic assigned native connector power-input pin evidence."""

from kicad_tooling.hwrepo.models import ComponentContract, NetlistContract


def connected_power_input_connector(reference: str = "J1", *, dnp: bool = False) -> NetlistContract:
    """Return a small connector netlist whose native power input lacks an authored role map."""
    return NetlistContract(
        components={
            reference: ComponentContract(value="Synthetic port", footprint="Synthetic:USB")
        },
        nets={"PORT_SUPPLY": (f"{reference}.1",)},
        dnp_components=(reference,) if dnp else (),
        component_symbols={reference: "Connector:USB_A"},
        component_pin_numbers={reference: ("1", "2")},
        pin_functions={f"{reference}.1": "VBUS", f"{reference}.2": "GND"},
        pin_electrical_types={f"{reference}.1": "power_in", f"{reference}.2": "passive"},
    )
