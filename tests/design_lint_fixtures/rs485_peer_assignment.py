"""Synthetic RS-485 peer pairs for the A/B net-asymmetry heuristic."""

from __future__ import annotations

from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract


def rs485_peer_assignment_netlist(
    *,
    assignments: tuple[tuple[str, str], ...] = (
        ("RS485_A", "RS485_B"),
        ("RS485_A", "RS485_B"),
        ("RS485_A", "RS485_C"),
    ),
    dnp_references: tuple[str, ...] = (),
) -> NetlistContract:
    """Create complete, explicitly identified transceivers with exact A/B roles."""
    references = tuple(f"U{index}" for index in range(1, len(assignments) + 1))
    nets: dict[str, list[str]] = {}
    for reference, (net_a, net_b) in zip(references, assignments, strict=True):
        nets.setdefault(net_a, []).append(f"{reference}.1")
        nets.setdefault(net_b, []).append(f"{reference}.2")
    return NetlistContract(
        components={
            reference: ComponentContract(
                value="SN65HVD485 synthetic transceiver",
                footprint="Synthetic:SOIC8",
            )
            for reference in references
        },
        nets={net: tuple(pins) for net, pins in nets.items()},
        dnp_components=dnp_references,
        component_symbols={reference: "Interface:RS485_Transceiver" for reference in references},
        pin_functions={
            f"{reference}.{number}": function
            for reference in references
            for number, function in (("1", "A"), ("2", "B"))
        },
        component_pin_numbers={reference: ("1", "2") for reference in references},
    )
