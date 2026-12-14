"""Small synthetic records shared by mapped transformer lint tests."""

from __future__ import annotations

from kicad_tooling.hwrepo.component_transformer_winding_map_models import (
    TransformerWindingMap,
    TransformerWindingMapPin,
    TransformerWindingMapRequirement,
    TransformerWindingMapSide,
)
from kicad_tooling.hwrepo.models import ComponentContract, NetlistContract

PIN_DATA = (("1", "PRI_A"), ("2", "PRI_B"), ("3", "SEC_A"), ("4", "SEC_B"))


def transformer_winding_map() -> TransformerWindingMap:
    """Return an exact project map for one synthetic custom transformer."""
    sides = tuple(
        TransformerWindingMapSide(
            id=name,
            pins=tuple(
                TransformerWindingMapPin(
                    number=number,
                    function=function,
                    electrical_type="passive",
                )
                for number, function in pin_data
            ),
        )
        for name, pin_data in (
            ("primary", PIN_DATA[:2]),
            ("secondary", PIN_DATA[2:]),
        )
    )
    return TransformerWindingMap(
        basis="Synthetic source-reviewed custom transformer pinout",
        requirements=(
            TransformerWindingMapRequirement(
                id="CUSTOM_ISOLATION_1",
                reference="T1",
                expected_value="Synthetic transformer",
                expected_symbol="Synthetic:CustomTransformer",
                expected_footprint="Synthetic:Transformer_4P",
                expected_part_id="SYNTH-TX-001",
                sides=sides,
                basis="Synthetic exact-part pinout map",
            ),
        ),
    )


def custom_transformer_netlist(*, shared_net: bool = True) -> NetlistContract:
    """Return source-shaped netlist evidence with or without a cross-side net."""
    nets = (
        {
            "PRI_B": ("T1.2",),
            "CROSS_SIDE": ("T1.3", "T1.1"),
            "SEC_B": ("T1.4",),
        }
        if shared_net
        else {
            "PRI_A": ("T1.1",),
            "PRI_B": ("T1.2",),
            "SEC_A": ("T1.3",),
            "SEC_B": ("T1.4",),
        }
    )
    return NetlistContract(
        components={
            "T1": ComponentContract(
                value="Synthetic transformer",
                footprint="Synthetic:Transformer_4P",
                part_id="SYNTH-TX-001",
            )
        },
        nets=nets,
        component_symbols={"T1": "Synthetic:CustomTransformer"},
        component_pin_numbers={"T1": tuple(number for number, _ in PIN_DATA)},
        pin_functions={f"T1.{number}": function for number, function in PIN_DATA},
        pin_electrical_types={f"T1.{number}": "passive" for number, _ in PIN_DATA},
    )
