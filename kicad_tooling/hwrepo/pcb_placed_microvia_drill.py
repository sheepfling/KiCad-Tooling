"""Compare native placed microvia drills with an authored minimum."""

from typing import Literal

from .model_primitives import NonEmptyText, PositiveCount, StrictModel
from .pcb_connectivity_observations import PcbViaObservation
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot


class PcbPlacedMicroviaDrillMap(StrictModel):
    """Project-specific minimum drill diameter for placed microvias."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    minimum_drill_nm: PositiveCount


def undersized_placed_microvia_drills(
    snapshot: PcbConnectivitySnapshot, requirement: PcbPlacedMicroviaDrillMap
) -> tuple[PcbViaObservation, ...]:
    """Return microvias below the inclusive nominal drill minimum."""
    if snapshot.schema_version != "18":
        raise ValueError("Placed microvia drill requires native PCB schema 18")
    return tuple(
        sorted(
            (
                via
                for via in snapshot.vias
                if via.kind == "micro" and via.drill_nm < requirement.minimum_drill_nm
            ),
            key=lambda via: via.id,
        )
    )
