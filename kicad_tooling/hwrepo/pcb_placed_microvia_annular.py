"""Compare placed microvia nominal annular widths with project limits."""

from typing import Literal

from .model_primitives import NonEmptyText, PositiveCount, StrictModel
from .pcb_connectivity_observations import PcbViaObservation
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot


class PcbPlacedMicroviaAnnularMap(StrictModel):
    """Minimum nominal radial copper width for placed microvias."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    minimum_annular_width_nm: PositiveCount


def undersized_placed_microvia_annuli(
    snapshot: PcbConnectivitySnapshot, requirement: PcbPlacedMicroviaAnnularMap
) -> tuple[PcbViaObservation, ...]:
    """Compare twice the radial width to retain half-nanometer boundaries."""
    if snapshot.schema_version != "18":
        raise ValueError("Placed microvia annulus requires native PCB schema 18")
    return tuple(
        sorted(
            (
                via
                for via in snapshot.vias
                if via.kind == "micro"
                and any(
                    width.diameter_nm - via.drill_nm < 2 * requirement.minimum_annular_width_nm
                    for width in via.layer_widths
                )
            ),
            key=lambda via: via.id,
        )
    )
