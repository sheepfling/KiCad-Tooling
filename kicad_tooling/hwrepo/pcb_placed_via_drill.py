"""Compare selected placed via drills with an authored minimum."""

from __future__ import annotations

from typing import Literal

from pydantic import model_validator

from .model_primitives import NonEmptyText, PositiveCount, StrictModel
from .pcb_connectivity_observations import PcbViaObservation
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot


class PcbPlacedViaDrillMap(StrictModel):
    """Minimum nominal drill for explicitly selected non-microvia kinds."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    kinds: tuple[Literal["through", "blind", "buried"], ...]
    minimum_drill_nm: PositiveCount

    @model_validator(mode="after")
    def distinct_kinds(self) -> PcbPlacedViaDrillMap:
        if not self.kinds or len(set(self.kinds)) != len(self.kinds):
            raise ValueError("Placed via kinds must be nonempty and distinct")
        return self


def undersized_placed_via_drills(
    snapshot: PcbConnectivitySnapshot, requirement: PcbPlacedViaDrillMap
) -> tuple[PcbViaObservation, ...]:
    """Return selected vias with a nominal drill below the inclusive minimum."""
    if snapshot.schema_version != "18":
        raise ValueError("Placed via drill requires native PCB schema 18")
    return tuple(
        sorted(
            (
                via
                for via in snapshot.vias
                if via.kind in requirement.kinds and via.drill_nm < requirement.minimum_drill_nm
            ),
            key=lambda via: via.id,
        )
    )
