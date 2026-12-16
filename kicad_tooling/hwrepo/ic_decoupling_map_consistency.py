"""Validate shared schematic and PCB decoupling declarations."""

from .ic_decoupling_models import IcDecouplingMap
from .pcb_decoupling_models import PcbDecouplingMap


def validate_decoupling_map_consistency(
    schematic: IcDecouplingMap | None, pcb: PcbDecouplingMap | None
) -> None:
    """Reject contradictory declarations for shared pads and footprints."""
    nets: dict[str, str] = {}
    footprints: dict[str, str] = {}

    def record(values: dict[str, str], key: str, value: str, kind: str) -> None:
        previous = values.setdefault(key.casefold(), value)
        if previous != value:
            raise ValueError(
                f"Decoupling declarations disagree on {kind} for {key}: {previous} / {value}"
            )

    for requirement in () if schematic is None else schematic.requirements:
        record(footprints, requirement.ic_reference, requirement.expected_ic_footprint, "footprint")
        record(nets, requirement.power_pin, requirement.power_net, "net")
        if requirement.return_pin is not None:
            record(nets, requirement.return_pin, requirement.return_net, "net")
        for capacitor in requirement.capacitors:
            record(footprints, capacitor.reference, capacitor.expected_footprint, "footprint")
            record(nets, capacitor.power_pin, requirement.power_net, "net")
            record(nets, capacitor.return_pin, requirement.return_net, "net")
    for placement in () if pcb is None else pcb.requirements:
        record(footprints, placement.ic_reference, placement.ic_footprint, "footprint")
        record(nets, placement.supply_pad, placement.supply_net, "net")
        record(nets, placement.return_pad, placement.return_net, "net")
        for cap in placement.capacitors:
            record(footprints, cap.reference, cap.footprint, "footprint")
            record(nets, cap.supply_pad, placement.supply_net, "net")
            record(nets, cap.return_pad, placement.return_net, "net")
