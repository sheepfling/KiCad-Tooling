"""Compare selected placed via diameters with an authored minimum."""

from __future__ import annotations

from typing import Literal

from pydantic import model_validator

from .model_primitives import NonEmptyText, PositiveCount, StrictModel
from .pcb_connectivity_observations import PcbViaObservation
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot


class PcbPlacedViaDiameterMap(StrictModel):
    """Minimum nominal diameter for explicitly selected non-microvia kinds."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    kinds: tuple[Literal["through", "blind", "buried"], ...]
    minimum_diameter_nm: PositiveCount

    @model_validator(mode="after")
    def distinct_kinds(self) -> PcbPlacedViaDiameterMap:
        if not self.kinds or len(set(self.kinds)) != len(self.kinds):
            raise ValueError("Placed via kinds must be nonempty and distinct")
        return self


def undersized_placed_via_diameters(
    snapshot: PcbConnectivitySnapshot, requirement: PcbPlacedViaDiameterMap
) -> tuple[PcbViaObservation, ...]:
    """Return selected vias with a nominal diameter below the inclusive minimum."""
    if snapshot.schema_version != "18":
        raise ValueError("Placed via diameter requires native PCB schema 18")
    return tuple(
        sorted(
            (
                via
                for via in snapshot.vias
                if via.kind in requirement.kinds
                and any(
                    width.diameter_nm < requirement.minimum_diameter_nm
                    for width in via.layer_widths
                )
            ),
            key=lambda via: via.id,
        )
    )
