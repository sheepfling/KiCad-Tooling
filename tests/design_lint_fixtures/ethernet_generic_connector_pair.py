"""Synthetic generic connector contacts on a recognized Ethernet PHY pair."""

from __future__ import annotations

from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract


def generic_ethernet_connector_pair_netlist(
    *,
    connector_functions: tuple[str, ...] = ("Pin_1", "Pin_2", "GND", "VBUS"),
    include_negative_contact: bool = True,
) -> NetlistContract:
    """Return a fully inventoried connector and fitted Ethernet PHY."""
    return NetlistContract(
        components={
            "J1": ComponentContract(
                value="Synthetic generic connector", footprint="Synthetic:Conn_01x04"
            ),
            "U1": ComponentContract(value="Synthetic Ethernet PHY", footprint="Synthetic:QFN"),
        },
        nets={
            "ETH_TX_P": ("J1.1", "U1.1"),
            "ETH_TX_N": (*(("J1.2",) if include_negative_contact else ()), "U1.2"),
            "ETH_RX_P": ("U1.3",),
            "ETH_RX_N": ("U1.4",),
            "BOARD_GND": ("J1.3", "U1.5"),
            "+3V3": ("J1.4", "U1.6"),
        },
        component_symbols={
            "J1": "Connector_Generic:Conn_01x04",
            "U1": "Synthetic:EthernetPhy",
        },
        pin_functions={
            **{f"J1.{index + 1}": function for index, function in enumerate(connector_functions)},
            "U1.1": "TDP",
            "U1.2": "TDN",
            "U1.3": "RDP",
            "U1.4": "RDN",
            "U1.5": "VSS",
            "U1.6": "VDD",
        },
        pin_electrical_types={
            **{f"J1.{index + 1}": "passive" for index in range(4)},
            "U1.1": "bidirectional",
            "U1.2": "bidirectional",
            "U1.3": "bidirectional",
            "U1.4": "bidirectional",
            "U1.5": "power_in",
            "U1.6": "power_in",
        },
        component_pin_numbers={
            "J1": ("1", "2", "3", "4"),
            "U1": ("1", "2", "3", "4", "5", "6"),
        },
    )
