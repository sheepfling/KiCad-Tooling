"""Compare explicit net-class drill defaults with board-wide drill floors."""

from dataclasses import dataclass
from typing import Literal

from .pcb_drc_measurements import distance_nanometers
from .pcb_drc_project_settings import (
    configured_minimum_microvia_drill_nm,
    configured_minimum_plated_hole_drill_nm,
)
from .pcb_netclass_references import pcb_netclass_definitions


@dataclass(frozen=True, slots=True)
class NetclassDrillBelowFloor:
    name: str
    via_kind: Literal["through", "micro"]
    drill_nm: int
    minimum_nm: int


def netclass_drills_below_floor(document: str) -> tuple[NetclassDrillBelowFloor, ...]:
    """Compare explicit positive defaults with the matching explicit board floor."""
    through_min = configured_minimum_plated_hole_drill_nm(document)
    micro_min = configured_minimum_microvia_drill_nm(document)
    findings: list[NetclassDrillBelowFloor] = []
    for item in pcb_netclass_definitions(document):
        pairs: tuple[tuple[Literal["through", "micro"], int | float | None, int | None], ...] = (
            ("through", item.via_drill, through_min),
            ("micro", item.microvia_drill, micro_min),
        )
        for kind, drill, minimum in pairs:
            if drill is None or minimum is None:
                continue
            drill_nm = distance_nanometers(drill, "Net-class via drill")
            if 0 < drill_nm < minimum:
                findings.append(NetclassDrillBelowFloor(item.name, kind, drill_nm, minimum))
    return tuple(findings)
