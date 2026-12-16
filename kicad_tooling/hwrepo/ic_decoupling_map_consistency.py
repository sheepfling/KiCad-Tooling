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
    if pcb is not None and (pcb.require_schematic_match or pcb.require_schematic_coverage):
        if schematic is None:
            raise ValueError("PCB decoupling requires a schematic decoupling map")
        by_supply = {item.power_pin.casefold(): item for item in schematic.requirements}
        for placement in pcb.requirements:
            match = by_supply.get(placement.supply_pad.casefold())
            if match is None:
                raise ValueError(f"PCB supply {placement.supply_pad} has no schematic requirement")
            if (
                match.return_pin is None
                or match.return_pin.casefold() != placement.return_pad.casefold()
            ):
                raise ValueError(
                    f"PCB return {placement.return_pad} must match the authored IC return pin"
                )
            if (match.power_net, match.return_net) != (placement.supply_net, placement.return_net):
                raise ValueError(f"PCB nets for {placement.supply_pad} must match the schematic")
            caps = {
                cap.reference.casefold(): (cap.power_pin.casefold(), cap.return_pin.casefold())
                for cap in match.capacitors
            }
            for cap in placement.capacitors:
                if caps.get(cap.reference.casefold()) != (
                    cap.supply_pad.casefold(),
                    cap.return_pad.casefold(),
                ):
                    raise ValueError(
                        f"PCB capacitor {cap.reference} must match the schematic requirement"
                    )
        if pcb.require_schematic_coverage:
            placements = {item.supply_pad.casefold(): item for item in pcb.requirements}
            for requirement in schematic.requirements:
                placement = placements.get(requirement.power_pin.casefold())
                if placement is None:
                    raise ValueError(f"Schematic supply {requirement.power_pin} lacks PCB coverage")
                if len(requirement.capacitors) > 1 and not (
                    placement.selection == "all"
                    or placement.selection == "minimum"
                    and placement.minimum_capacitors == len(placement.capacitors)
                ):
                    raise ValueError(
                        f"PCB selection for {requirement.power_pin} must be all to cover the schematic capacitor bank"
                    )
                expected = {
                    (cap.reference.casefold(), cap.power_pin.casefold(), cap.return_pin.casefold())
                    for cap in requirement.capacitors
                }
                actual = {
                    (cap.reference.casefold(), cap.supply_pad.casefold(), cap.return_pad.casefold())
                    for cap in placement.capacitors
                }
                if expected != actual:
                    raise ValueError(
                        f"PCB capacitors for {requirement.power_pin} lack schematic coverage"
                    )
