"""Compare native placed microvia copper widths with an authored minimum."""

from typing import Literal

from .model_primitives import NonEmptyText, PositiveCount, StrictModel
from .pcb_connectivity_observations import PcbViaObservation
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot


class PcbPlacedMicroviaDiameterMap(StrictModel):
    """Project-specific minimum copper diameter for placed microvias."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    minimum_diameter_nm: PositiveCount


def undersized_placed_microvias(
    snapshot: PcbConnectivitySnapshot, requirement: PcbPlacedMicroviaDiameterMap
) -> tuple[PcbViaObservation, ...]:
    """Return microvias with any copper layer below the inclusive minimum."""
    if snapshot.schema_version != "18":
        raise ValueError("Placed microvia diameter requires native PCB schema 18")
    return tuple(
        sorted(
            (
                via
                for via in snapshot.vias
                if via.kind == "micro"
                and any(
                    width.diameter_nm < requirement.minimum_diameter_nm
                    for width in via.layer_widths
                )
            ),
            key=lambda via: via.id,
        )
    )
