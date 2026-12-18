"""Synthetic footprint peer netlists for surface parity tests."""

from kicad_tooling.hwrepo.models import ComponentContract, NetlistContract


def footprint_peer_parity_netlist(
    *,
    fault: bool,
    open_peer: bool = False,
    all_open: bool = False,
    functions: tuple[str, str] = ("Pin_1", "Pin_2"),
) -> NetlistContract:
    components = {
        reference: ComponentContract(
            value="Synthetic two-contact connector",
            footprint="Synthetic:Connector_2x1",
        )
        for reference in ("J1", "J2")
    }
    return NetlistContract(
        components=components,
        nets={
            "SYNTHETIC_GROUND": ("J1.1", "J2.1"),
            **({"SYNTHETIC_SIGNAL_A": ("J1.2",)} if not all_open else {}),
            **({"SYNTHETIC_SIGNAL_B": ("J2.2",)} if fault and not open_peer else {}),
            **(
                {"SYNTHETIC_SIGNAL_A": ("J1.2", "J2.2")}
                if not fault and not open_peer and not all_open
                else {}
            ),
        },
        component_symbols={
            "J1": "Synthetic:GenericPort",
            "J2": "Synthetic:GenericPortAlias",
        },
        component_pin_numbers={"J1": ("1", "2"), "J2": ("1", "2")},
        pin_functions={
            "J1.1": functions[0],
            "J1.2": functions[1],
            "J2.1": functions[0],
            "J2.2": functions[1],
        },
        pin_electrical_types={
            f"{reference}.{number}": (
                {
                    "BIAS_IN": "power_in",
                    "UART_RX": "input",
                    "BIAS_OUT": "power_out",
                    "UART_TX": "output",
                    "DATA_IO": "bidirectional",
                }.get(functions[int(number) - 1], "passive")
            )
            for reference in ("J1", "J2")
            for number in ("1", "2")
        },
    )
