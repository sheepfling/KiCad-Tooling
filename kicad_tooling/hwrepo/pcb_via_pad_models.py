"""Typed source-bound observations of native via-drill and SMD-pad overlap."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from collections.abc import Set as AbstractSet
from typing import Literal, Protocol

from pydantic import model_validator

from .model_primitives import Digest, NetName, Reference, StrictModel
from .pcb_connectivity_observations import (
    PcbPadConnectivityObservation,
    PcbViaObservation,
)


class PcbViaPadOverlapObservation(StrictModel):
    """One native via drill shape intersecting fitted SMD pad copper."""

    via_id: Digest
    pad: Reference
    layer: Literal["F.Cu", "B.Cu"]
    via_net: NetName | None
    pad_net: NetName | None
    via_tented_on_layer: bool

    @model_validator(mode="after")
    def exact_surface_layer(self) -> PcbViaPadOverlapObservation:
        if self.layer not in {"F.Cu", "B.Cu"}:
            raise ValueError("Native via-pad overlap must use an outer copper layer")
        return self


class _ViaPadSnapshot(Protocol):
    @property
    def schema_version(self) -> str: ...

    @property
    def via_pad_overlaps(self) -> Sequence[PcbViaPadOverlapObservation]: ...

    @property
    def copper_layers(self) -> Sequence[str]: ...

    @property
    def model_fields_set(self) -> AbstractSet[str]: ...


def validate_via_pad_overlap_snapshot(
    snapshot: _ViaPadSnapshot,
    pads_by_reference: Mapping[str, PcbPadConnectivityObservation],
    vias_by_id: Mapping[str, PcbViaObservation],
) -> None:
    """Bind each overlap to an observed fitted pad, via, and shared copper span."""
    schema_version = int(snapshot.schema_version)
    observations = snapshot.via_pad_overlaps
    field_name = "via_pad_overlaps"
    if schema_version >= 24 and field_name not in snapshot.model_fields_set:
        raise ValueError("Native PCB schema v24+ requires explicit via-pad overlap evidence")
    if schema_version < 24:
        if observations:
            raise ValueError("Native via-pad overlap evidence requires PCB schema v24+")
        return

    keys = [(item.via_id, item.pad.casefold(), item.layer.casefold()) for item in observations]
    if len(keys) != len(set(keys)):
        raise ValueError("Native PCB via-pad overlap identities must be unique")
    layer_indexes = {layer.casefold(): index for index, layer in enumerate(snapshot.copper_layers)}
    for item in observations:
        pad = pads_by_reference.get(item.pad.casefold())
        via = vias_by_id.get(item.via_id)
        if pad is None or pad.dnp:
            raise ValueError("Native via-pad overlap refers to an absent or unfitted pad")
        if via is None:
            raise ValueError("Native via-pad overlap refers to an unobserved via")
        if pad.net != item.pad_net or via.net != item.via_net:
            raise ValueError("Native via-pad overlap net evidence differs from its inventory")
        if item.layer.casefold() not in {
            center.layer.casefold() for center in pad.outer_copper_centers
        }:
            raise ValueError("Native via-pad overlap layer is absent from the exact SMD pad")
        start = layer_indexes.get(via.start_layer.casefold())
        end = layer_indexes.get(via.end_layer.casefold())
        layer = layer_indexes.get(item.layer.casefold())
        if (
            start is None
            or end is None
            or layer is None
            or not min(start, end) <= layer <= max(start, end)
        ):
            raise ValueError("Native via-pad overlap layer is outside the observed via span")
