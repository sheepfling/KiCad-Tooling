"""Review nominal via dimensions in explicit net-class routing defaults."""

from dataclasses import dataclass
from typing import Literal

from .pcb_drc_measurements import distance_nanometers
from .pcb_netclass_references import netclass_via_defaults


@dataclass(frozen=True, slots=True)
class NonpositiveNetclassAnnulus:
    name: str
    via_kind: Literal["through", "micro"]
    diameter_nm: int
    drill_nm: int


def nonpositive_netclass_annuli(document: str) -> tuple[NonpositiveNetclassAnnulus, ...]:
    """Find explicit positive drill/diameter pairs with no nominal annular ring."""
    findings: list[NonpositiveNetclassAnnulus] = []
    kinds: tuple[Literal["through", "micro"], ...] = ("through", "micro")
    for kind in kinds:
        for name, diameter, drill in netclass_via_defaults(document, micro=kind == "micro"):
            if diameter is None or drill is None:
                continue
            diameter_nm = distance_nanometers(diameter, "Net-class via diameter")
            drill_nm = distance_nanometers(drill, "Net-class via drill")
            if diameter_nm and drill_nm and diameter_nm <= drill_nm:
                findings.append(NonpositiveNetclassAnnulus(name, kind, diameter_nm, drill_nm))
    return tuple(findings)
