"""Synthetic connector assignments on MCU SWD/JTAG signal pairs."""

from __future__ import annotations

from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract


def generic_debug_connector_pair_netlist(
    *,
    endpoint_functions: tuple[str, str] = ("JTMS/SWDIO", "JTCK/SWCLK"),
    connector_functions: tuple[str, ...] = ("Pin_1", "Pin_2", "Pin_3", "Pin_4"),
    same_signal_net: bool = False,
    connector_dnp: bool = False,
    endpoint_dnp: bool = False,
) -> NetlistContract:
    """Return a complete synthetic debug connector and fitted MCU endpoint."""
    nets: dict[str, tuple[str, ...]] = {
        "DEBUG_TDI": ("J1.3", "U1.3"),
        "DEBUG_TDO": ("J1.4", "U1.4"),
    }
    if same_signal_net:
        nets["DEBUG_SHARED"] = ("J1.1", "U1.1", "J1.2", "U1.2")
    else:
        nets["DEBUG_DATA"] = ("J1.1", "U1.1")
        nets["DEBUG_CLOCK"] = ("J1.2", "U1.2")
    return NetlistContract(
        components={
            "J1": ComponentContract(
                value="Synthetic generic connector", footprint="Synthetic:Conn_01x04"
            ),
            "U1": ComponentContract(value="Synthetic MCU", footprint="Synthetic:QFP"),
        },
        nets=nets,
        dnp_components=tuple(
            reference
            for reference, selected in (("J1", connector_dnp), ("U1", endpoint_dnp))
            if selected
        ),
        component_symbols={
            "J1": "Connector_Generic:Conn_01x04",
            "U1": "Synthetic:MCU",
        },
        component_pin_numbers={
            "J1": ("1", "2", "3", "4"),
            "U1": ("1", "2", "3", "4"),
        },
        pin_functions={
            **{
                f"J1.{number}": function
                for number, function in enumerate(connector_functions, start=1)
            },
            "U1.1": endpoint_functions[0],
            "U1.2": endpoint_functions[1],
            "U1.3": "JTDI",
            "U1.4": "JTDO",
        },
        pin_electrical_types={
            **{f"J1.{number}": "passive" for number in range(1, 5)},
            "U1.1": "bidirectional",
            "U1.2": "input",
            "U1.3": "input",
            "U1.4": "output",
        },
    )
