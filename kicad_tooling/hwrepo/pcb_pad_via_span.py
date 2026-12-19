"""Screen native copper-connected via counts at explicitly mapped pads."""

from __future__ import annotations

from typing import Literal

from pydantic import Field, model_validator

from .model_primitives import NonEmptyText, PositiveCount, Reference, StrictModel
from .pcb_connectivity_observations import PcbPadConnectivityObservation, PcbViaObservation
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .pcb_required_via_span import (
    PcbRequiredViaSpan,
    required_via_span_members,
)


class PcbPadViaSpan(PcbRequiredViaSpan):
    """A via-span requirement restricted to one fitted footprint pad."""

    pad: Reference
    footprint: NonEmptyText
    maximum_center_distance_nm: PositiveCount | None = None

    @model_validator(mode="after")
    def pad_reference(self) -> PcbPadViaSpan:
        if self.pad.count(".") != 1:
            raise ValueError("Pad via span requires an exact reference and pad number")
        return self


class PcbPadViaSpanMap(StrictModel):
    """Reviewed pad-connected via requirements."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    requirements: tuple[PcbPadViaSpan, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def unique_requirements(self) -> PcbPadViaSpanMap:
        ids = {item.id.casefold() for item in self.requirements}
        scopes = {
            (item.pad.casefold(), item.kind, frozenset((item.start_layer, item.end_layer)))
            for item in self.requirements
        }
        if len(ids) != len(self.requirements) or len(scopes) != len(self.requirements):
            raise ValueError("Pad via span IDs and scopes must be unique")
        identities: dict[str, tuple[str, str]] = {}
        for item in self.requirements:
            identity = (item.footprint, item.net)
            previous = identities.setdefault(item.pad.casefold(), identity)
            if previous != identity:
                raise ValueError("Pad via span requirements disagree on footprint or net")
        return self


def pad_via_span_observation(
    snapshot: PcbConnectivitySnapshot, requirement: PcbPadViaSpan
) -> tuple[PcbPadConnectivityObservation | None, tuple[PcbViaObservation, ...], bool]:
    """Return the pad, connected matching centers and whether its identity is verified."""
    matches = tuple(p for p in snapshot.pads if p.pad.casefold() == requirement.pad.casefold())
    pad = matches[0] if len(matches) == 1 else None
    valid = (
        pad is not None
        and not pad.dnp
        and pad.footprint == requirement.footprint
        and pad.net == requirement.net
        and (
            requirement.maximum_center_distance_nm is None
            or (pad.physical_count == 1 and len(pad.positions_nm) == 1)
        )
    )
    connected = required_via_span_members(
        snapshot, requirement, pad.connected_vias if pad is not None and valid else ()
    )
    if valid and pad is not None and requirement.maximum_center_distance_nm is not None:
        x, y = pad.positions_nm[0]
        limit = requirement.maximum_center_distance_nm
        connected = tuple(
            via for via in connected if (via.x_nm - x) ** 2 + (via.y_nm - y) ** 2 <= limit**2
        )
    return pad, connected, valid
