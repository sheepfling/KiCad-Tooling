"""Synthetic generic connector assignments on native I3C SDA/SCL pairs."""

from __future__ import annotations

from kicad_tooling.hwrepo.models import ComponentContract, NetlistContract


def generic_i3c_connector_pair_netlist(
    *,
    connector_functions: tuple[str, ...] = ("Pin_1", "Pin_2", "Pin_3", "Pin_4"),
    endpoint_functions: tuple[str, ...] = ("I3C1_SDA", "I3C1_SCL", "VSS", "VDD"),
    include_scl_contact: bool = True,
    dnp: tuple[str, ...] = (),
) -> NetlistContract:
    """Return a complete generic connector and fitted I3C endpoint inventory."""
    nets = {
        "I3C_SDA": ("J1.1", "U1.1"),
        "I3C_SCL": ("U1.2", *(("J1.2",) if include_scl_contact else ())),
        "BOARD_GND": ("J1.4", "U1.3"),
        "+3V3": ("J1.3", "U1.4"),
    }
    return NetlistContract(
        components={
            "J1": ComponentContract(
                value="Synthetic generic connector", footprint="Synthetic:Conn_01x04"
            ),
            "U1": ComponentContract(value="Synthetic I3C endpoint", footprint="Synthetic:QFN"),
        },
        nets=nets,
        component_symbols={
            "J1": "Connector_Generic:Conn_01x04",
            "U1": "Synthetic:I3C_Controller",
        },
        pin_functions={
            **{f"J1.{index + 1}": function for index, function in enumerate(connector_functions)},
            **{f"U1.{index + 1}": function for index, function in enumerate(endpoint_functions)},
        },
        pin_electrical_types={
            "J1.1": "passive",
            "J1.2": "passive",
            "J1.3": "passive",
            "J1.4": "passive",
            "U1.1": "bidirectional",
            "U1.2": "bidirectional",
            "U1.3": "power_in",
            "U1.4": "power_in",
        },
        component_pin_numbers={"J1": ("1", "2", "3", "4"), "U1": ("1", "2", "3", "4")},
        dnp_components=dnp,
    )
