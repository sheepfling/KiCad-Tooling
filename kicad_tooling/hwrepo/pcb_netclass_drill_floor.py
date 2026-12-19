"""Compare explicit net-class drill defaults with board-wide drill floors."""

from dataclasses import dataclass
from typing import Literal

from .pcb_drc_measurements import distance_nanometers
from .pcb_drc_project_settings import (
    configured_minimum_microvia_drill_nm,
    configured_minimum_plated_hole_drill_nm,
)
from .pcb_netclass_references import netclass_via_defaults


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
    kinds: tuple[tuple[Literal["through", "micro"], int | None], ...] = (
        ("through", through_min),
        ("micro", micro_min),
    )
    for kind, minimum in kinds:
        if minimum is None:
            continue
        for name, _, drill in netclass_via_defaults(document, micro=kind == "micro"):
            if drill is None:
                continue
            drill_nm = distance_nanometers(drill, "Net-class via drill")
            if 0 < drill_nm < minimum:
                findings.append(NetclassDrillBelowFloor(name, kind, drill_nm, minimum))
    return tuple(findings)
