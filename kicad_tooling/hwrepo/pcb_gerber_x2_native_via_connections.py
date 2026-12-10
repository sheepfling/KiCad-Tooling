"""Join X2 via pads only when native span and plated drill evidence agree."""

from __future__ import annotations

from .pcb_gerber_x2_excellon import PlatedDrillEvidence
from .pcb_gerber_x2_models import PcbGerberX2NetTieAuthorization
from .pcb_gerber_x2_topology_graph import CopperConnectivityGraph, make_contact_point
from .pcb_gerber_x2_via_spans import (
    CONTACT_TOLERANCE_MM,
    native_via_drill_index,
    native_via_layer_indexes,
)


def _via_pad_parts_for_layer(
    graph: CopperConnectivityGraph,
    via_net: str,
    layer_index: int,
    point: object,
) -> tuple[int, ...]:
    candidates = graph.parts_at(layer_index, point, CONTACT_TOLERANCE_MM)
    matching = tuple(
        index
        for index in candidates
        if (aperture_function := graph.parts[index].feature.aperture_function) is not None
        and aperture_function.casefold().startswith("viapad")
        and graph.parts[index].feature.net.casefold() == via_net.casefold()
    )
    feature_ids = {graph.parts[index].feature.feature_id for index in matching}
    if len(feature_ids) != 1:
        return ()
    feature_id = next(iter(feature_ids))
    return tuple(index for index in matching if graph.parts[index].feature.feature_id == feature_id)


def connect_source_native_vias(
    graph: CopperConnectivityGraph,
    drills: tuple[PlatedDrillEvidence, ...],
    authorization: PcbGerberX2NetTieAuthorization,
) -> None:
    """Join uniquely identified X2 via pads across a native plated span.

    D356 may omit a via test record. In that case the exact source-bound native
    via, its uniquely matched plated drill hit, and one attributed X2 ViaPad
    feature on every layer in the native span can still establish a reviewed
    topology connection. Missing or ambiguous X2 pads leave the graph unjoined.
    """
    claimed_drills: set[tuple[int, int]] = set()
    for via in sorted(authorization.native_vias, key=lambda item: item.id):
        if via.net is None or via.multiplicity != 1:
            continue
        if native_via_drill_index(via, drills, authorization, claimed_drills) is None:
            continue

        x_mm = via.x_nm / 1_000_000
        y_mm = -via.y_nm / 1_000_000
        point = make_contact_point(x_mm, y_mm)
        parts: list[int] = []
        for layer_index in native_via_layer_indexes(via, authorization):
            layer_parts = _via_pad_parts_for_layer(graph, via.net, layer_index, point)
            if not layer_parts:
                break
            parts.extend(layer_parts)
        else:
            graph.connect_same_net(parts)
