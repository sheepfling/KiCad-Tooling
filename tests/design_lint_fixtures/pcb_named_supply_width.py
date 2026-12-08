"""Small synthetic passive-pin fixture for named-supply width-map review."""

from __future__ import annotations

from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract


def passive_supply_netlist(
    nets: dict[str, tuple[str, ...]] | None = None,
) -> NetlistContract:
    """Build a connector netlist with no native power-type pin metadata."""
    selected_nets = nets or {
        "+5V": ("J1.1",),
        "GND": ("J1.2",),
        "/Power/VMOT": ("J1.3",),
        "V-": ("J1.4",),
        "VBUS_SENSE": ("J1.5",),
        "5V_REF": ("J1.6",),
        "SDA": ("J1.7",),
    }
    pins = tuple(pin for assigned in selected_nets.values() for pin in assigned)
    return NetlistContract(
        components={"J1": ComponentContract(value="Synthetic connector", footprint="")},
        nets=selected_nets,
        pin_functions={pin: "passive contact" for pin in pins},
        pin_electrical_types={pin: "passive" for pin in pins},
        component_pin_numbers={"J1": tuple(pin.rsplit(".", 1)[1] for pin in pins)},
    )
