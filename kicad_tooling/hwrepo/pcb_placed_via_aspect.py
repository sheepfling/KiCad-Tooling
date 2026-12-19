"""Compare placed via drills with reviewed depth and aspect limits."""

from __future__ import annotations

from typing import Literal

from pydantic import model_validator

from .model_primitives import NonEmptyText, StrictModel
from .pcb_connectivity_observations import PcbViaObservation
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .pcb_copper_stack_models import is_canonical_copper_layer
from .pcb_via_aspect import PcbViaAspectLimit, via_aspect_satisfied


class PcbPlacedViaAspectRequirement(PcbViaAspectLimit):
    """Reviewed depth and ratio for one exact copper-layer span."""

    kind: Literal["through", "blind", "buried", "micro"]
    start_layer: NonEmptyText
    end_layer: NonEmptyText

    @model_validator(mode="after")
    def distinct_layers(self) -> PcbPlacedViaAspectRequirement:
        if not all(
            is_canonical_copper_layer(layer) for layer in (self.start_layer, self.end_layer)
        ):
            raise ValueError("Via aspect span requires canonical copper layers")
        if self.start_layer.casefold() == self.end_layer.casefold():
            raise ValueError("Via aspect span must contain distinct layers")
        return self


class PcbPlacedViaAspectMap(StrictModel):
    """Project-reviewed limits keyed by exact native via span."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    spans: tuple[PcbPlacedViaAspectRequirement, ...]

    @model_validator(mode="after")
    def distinct_spans(self) -> PcbPlacedViaAspectMap:
        keys = [
            (item.kind, frozenset((item.start_layer.casefold(), item.end_layer.casefold())))
            for item in self.spans
        ]
        if not keys or len(set(keys)) != len(keys):
            raise ValueError("Via aspect spans must be nonempty and distinct")
        return self


def via_aspect_requirement(
    via: PcbViaObservation, requirement: PcbPlacedViaAspectMap
) -> PcbPlacedViaAspectRequirement | None:
    """Match the native layer span without assuming board thickness."""
    span = {via.start_layer.casefold(), via.end_layer.casefold()}
    return next(
        (
            item
            for item in requirement.spans
            if via.kind == item.kind
            and span == {item.start_layer.casefold(), item.end_layer.casefold()}
        ),
        None,
    )


def validate_via_aspect_span(span: PcbPlacedViaAspectRequirement, stack: tuple[str, ...]) -> None:
    """Reject authored spans incompatible with the observed copper stack."""
    if span.start_layer not in stack or span.end_layer not in stack:
        raise ValueError("Via aspect span is absent from the native copper stack")
    first, last = sorted((stack.index(span.start_layer), stack.index(span.end_layer)))
    outer_count = int(first == 0) + int(last == len(stack) - 1)
    expected = {"through": 2, "blind": 1, "buried": 0}
    if span.kind in expected and outer_count != expected[span.kind]:
        raise ValueError("Via aspect kind conflicts with the native copper span")
    if span.kind == "micro" and last - first != 1:
        raise ValueError("Microvia aspect span must use adjacent copper layers")


def excessive_placed_via_aspects(
    snapshot: PcbConnectivitySnapshot, requirement: PcbPlacedViaAspectMap
) -> tuple[PcbViaObservation, ...]:
    """Return vias exceeding a reviewed limit for their exact span."""
    if snapshot.schema_version != "18":
        raise ValueError("Placed via aspect requires native PCB schema 18")
    for span in requirement.spans:
        validate_via_aspect_span(span, snapshot.copper_layers)
    return tuple(
        sorted(
            (
                via
                for via in snapshot.vias
                if (limit := via_aspect_requirement(via, requirement)) is not None
                and not via_aspect_satisfied(
                    via.drill_nm, limit.drill_depth_um, limit.maximum_ratio_milli
                )
            ),
            key=lambda via: via.id,
        )
    )
