"""Compare authored via-span inventories with native PCB observations."""

from __future__ import annotations

from typing import Literal

from pydantic import Field, model_validator

from .model_primitives import Identifier, NetName, NonEmptyText, PositiveCount, StrictModel
from .pcb_connectivity_observations import PcbViaObservation
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .pcb_copper_stack_models import is_canonical_copper_layer
from .pcb_via_span import validate_via_span


class PcbRequiredViaSpan(StrictModel):
    """Minimum distinct native via instances for an exact net and span."""

    id: Identifier
    basis: NonEmptyText
    net: NetName
    kind: Literal["through", "blind", "buried", "micro"]
    start_layer: NonEmptyText
    end_layer: NonEmptyText
    minimum_count: PositiveCount

    @model_validator(mode="after")
    def valid_layers(self) -> PcbRequiredViaSpan:
        if self.net == "*":
            raise ValueError("Required via span needs an exact net")
        if not all(
            is_canonical_copper_layer(layer) for layer in (self.start_layer, self.end_layer)
        ):
            raise ValueError("Required via span requires canonical copper layers")
        if self.start_layer == self.end_layer:
            raise ValueError("Required via span requires distinct layers")
        return self


class PcbRequiredViaSpanMap(StrictModel):
    """Project-authored minimum counts for specific net transitions."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    requirements: tuple[PcbRequiredViaSpan, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def unique_scopes(self) -> PcbRequiredViaSpanMap:
        ids = {item.id.casefold() for item in self.requirements}
        scopes = {
            (item.net.casefold(), item.kind, frozenset((item.start_layer, item.end_layer)))
            for item in self.requirements
        }
        if len(ids) != len(self.requirements) or len(scopes) != len(self.requirements):
            raise ValueError("Required via span IDs and scopes must be unique")
        return self


def required_via_span_members(
    snapshot: PcbConnectivitySnapshot,
    requirement: PcbRequiredViaSpan,
    connected_ids: tuple[str, ...] | None = None,
) -> tuple[PcbViaObservation, ...]:
    """Return distinct observed via identities on the exact authored net and span."""
    if snapshot.schema_version != "18":
        raise ValueError("Required via span needs native PCB schema 18")
    validate_via_span(
        requirement.kind, requirement.start_layer, requirement.end_layer, snapshot.copper_layers
    )
    layers = {requirement.start_layer, requirement.end_layer}
    matching = sorted(
        (
            via
            for via in snapshot.vias
            if (connected_ids is None or via.id in connected_ids)
            and via.kind == requirement.kind
            and via.net is not None
            and via.net.casefold() == requirement.net.casefold()
            and {via.start_layer, via.end_layer} == layers
        ),
        key=lambda via: via.id,
    )
    return distinct_via_centers(tuple(matching))


def distinct_via_centers(vias: tuple[PcbViaObservation, ...]) -> tuple[PcbViaObservation, ...]:
    """Count coincident native instances once, using stable identity order."""
    centers: dict[tuple[int, int], PcbViaObservation] = {}
    for via in sorted(vias, key=lambda item: item.id):
        centers.setdefault((via.x_nm, via.y_nm), via)
    return tuple(centers.values())


def missing_required_via_spans(
    snapshot: PcbConnectivitySnapshot, specification: PcbRequiredViaSpanMap
) -> tuple[tuple[PcbRequiredViaSpan, tuple[PcbViaObservation, ...]], ...]:
    """Return requirements whose native inventory is below the authored count."""
    missing: list[tuple[PcbRequiredViaSpan, tuple[PcbViaObservation, ...]]] = []
    for requirement in sorted(specification.requirements, key=lambda item: item.id.casefold()):
        members = required_via_span_members(snapshot, requirement)
        if len(members) < requirement.minimum_count:
            missing.append((requirement, members))
    return tuple(missing)
