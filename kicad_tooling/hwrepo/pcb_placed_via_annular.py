"""Compare placed via nominal annular widths with project limits."""

from __future__ import annotations

from typing import Literal

from pydantic import model_validator

from .model_primitives import NonEmptyText, PositiveCount, StrictModel
from .pcb_connectivity_observations import PcbViaObservation
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot


class PcbPlacedViaAnnularMap(StrictModel):
    """Minimum nominal radial copper width for placed vias."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    kinds: tuple[Literal["through", "blind", "buried"], ...]
    minimum_annular_width_nm: PositiveCount

    @model_validator(mode="after")
    def distinct_kinds(self) -> PcbPlacedViaAnnularMap:
        if not self.kinds or len(set(self.kinds)) != len(self.kinds):
            raise ValueError("Placed via kinds must be nonempty and distinct")
        return self


def undersized_placed_via_annuli(
    snapshot: PcbConnectivitySnapshot, requirement: PcbPlacedViaAnnularMap
) -> tuple[PcbViaObservation, ...]:
    """Compare twice the radial width to retain half-nanometer boundaries."""
    if snapshot.schema_version != "18":
        raise ValueError("Placed via annulus requires native PCB schema 18")
    return tuple(
        sorted(
            (
                via
                for via in snapshot.vias
                if via.kind in requirement.kinds
                and any(
                    width.diameter_nm - via.drill_nm < 2 * requirement.minimum_annular_width_nm
                    for width in via.layer_widths
                )
            ),
            key=lambda via: via.id,
        )
    )
