"""Reject contradictory shared thermal-via and decoupling declarations."""

from __future__ import annotations

from .ic_decoupling_models import IcDecouplingMap
from .pcb_decoupling_models import PcbDecouplingMap
from .pcb_thermal_via_models import PcbThermalViaMap


def validate_thermal_via_map_consistency(
    thermal: PcbThermalViaMap | None,
    schematic: IcDecouplingMap | None,
    pcb: PcbDecouplingMap | None,
) -> None:
    """Compare only explicitly shared component and pad identities."""
    if thermal is None:
        return
    footprints: dict[str, str] = {}
    nets: dict[str, str] = {}
    for item in () if schematic is None else schematic.requirements:
        footprints[item.ic_reference.casefold()] = item.expected_ic_footprint
        nets[item.power_pin.casefold()] = item.power_net
        if item.return_pin is not None:
            nets[item.return_pin.casefold()] = item.return_net
        for cap in item.capacitors:
            footprints[cap.reference.casefold()] = cap.expected_footprint
            nets[cap.power_pin.casefold()] = item.power_net
            nets[cap.return_pin.casefold()] = item.return_net
    for placement in () if pcb is None else pcb.requirements:
        footprints[placement.ic_reference.casefold()] = placement.ic_footprint
        nets[placement.supply_pad.casefold()] = placement.supply_net
        nets[placement.return_pad.casefold()] = placement.return_net
        for capacitor in placement.capacitors:
            footprints[capacitor.reference.casefold()] = capacitor.footprint
            nets[capacitor.supply_pad.casefold()] = placement.supply_net
            nets[capacitor.return_pad.casefold()] = placement.return_net
    for requirement in thermal.requirements:
        declarations = [
            (requirement.reference, requirement.footprint, footprints, "footprint"),
            (requirement.pad, requirement.net, nets, "net"),
        ]
        declarations.extend(
            (pad, requirement.net, nets, "net") for pad in requirement.shared_plane_pads or ()
        )
        for key, value, known, label in declarations:
            previous = known.get(key.casefold())
            if previous is not None and previous != value:
                raise ValueError(
                    f"Thermal-via and decoupling declarations disagree on {label} for "
                    f"{key}: {previous} / {value}"
                )
