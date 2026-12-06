"""Synthetic passive connector return contacts for pinout-coverage lint."""

from __future__ import annotations

from kicad_tooling.hwrepo.models import ComponentContract, NetlistContract


def passive_return_connector_netlist(
    *,
    function: str | None = "GND",
    electrical_type: str = "passive",
    connected: bool = True,
    dnp_references: tuple[str, ...] = (),
    references: tuple[str, ...] = ("J1", "J2"),
) -> NetlistContract:
    """Build connector pins with distinct assigned return nets and signal controls."""
    nets: dict[str, tuple[str, ...]] = {}
    for index, reference in enumerate(references, start=1):
        if connected:
            return_label = chr(ord("A") + index - 1)
            nets[f"RETURN_{return_label}"] = (f"{reference}.1",)
        nets[f"SIGNAL_{index}"] = (f"{reference}.2",)
    return NetlistContract(
        components={
            reference: ComponentContract(
                value=f"Synthetic passive return port {reference}",
                footprint="Synthetic:DB9",
            )
            for reference in references
        },
        nets=nets,
        dnp_components=dnp_references,
        component_symbols={reference: "Synthetic:PassiveReturnPort" for reference in references},
        component_pin_numbers={reference: ("1", "2") for reference in references},
        pin_functions={
            **({f"{reference}.1": function for reference in references} if function else {}),
            **{f"{reference}.2": "DATA" for reference in references},
        },
        pin_electrical_types={
            **{f"{reference}.1": electrical_type for reference in references},
            **{f"{reference}.2": "passive" for reference in references},
        },
    )
