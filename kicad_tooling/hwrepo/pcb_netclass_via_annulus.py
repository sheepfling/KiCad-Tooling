"""Review nominal via dimensions in explicit net-class routing defaults."""

from dataclasses import dataclass
from typing import Literal

from .pcb_drc_measurements import distance_nanometers
from .pcb_netclass_references import pcb_netclass_definitions


@dataclass(frozen=True, slots=True)
class NonpositiveNetclassAnnulus:
    name: str
    via_kind: Literal["through", "micro"]
    diameter_nm: int
    drill_nm: int


def nonpositive_netclass_annuli(document: str) -> tuple[NonpositiveNetclassAnnulus, ...]:
    """Find explicit positive drill/diameter pairs with no nominal annular ring."""
    findings: list[NonpositiveNetclassAnnulus] = []
    for item in pcb_netclass_definitions(document):
        pairs: tuple[
            tuple[Literal["through", "micro"], int | float | None, int | float | None], ...
        ] = (
            ("through", item.via_diameter, item.via_drill),
            ("micro", item.microvia_diameter, item.microvia_drill),
        )
        for kind, diameter, drill in pairs:
            if diameter is None or drill is None:
                continue
            diameter_nm = distance_nanometers(diameter, "Net-class via diameter")
            drill_nm = distance_nanometers(drill, "Net-class via drill")
            # Zero may represent an inherited or unset value.
            if diameter_nm and drill_nm and diameter_nm <= drill_nm:
                findings.append(NonpositiveNetclassAnnulus(item.name, kind, diameter_nm, drill_nm))
    return tuple(findings)
