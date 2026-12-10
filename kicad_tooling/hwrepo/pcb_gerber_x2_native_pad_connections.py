"""Join native through-hole pads only when X2 and PTH evidence agree."""

from __future__ import annotations

from collections import defaultdict

from .pcb_connectivity_observations import PcbPadConnectivityObservation
from .pcb_gerber_x2_drill_bindings import (
    DRILL_MATCH_TOLERANCE_MM,
    matching_plated_drill_hits,
)
from .pcb_gerber_x2_excellon import PlatedDrillEvidence
from .pcb_gerber_x2_models import PcbGerberX2NetTieAuthorization
from .pcb_gerber_x2_topology_graph import CopperConnectivityGraph, make_contact_point

NANOMETRES_PER_MILLIMETRE = 1_000_000


def _component_pad_parts_for_layer(
    graph: CopperConnectivityGraph,
    pad: str,
    net: str,
    layer_index: int,
    point: object,
) -> tuple[int, ...]:
    candidates = graph.parts_at(layer_index, point, DRILL_MATCH_TOLERANCE_MM)
    component_pads: list[int] = []
    for index in candidates:
        feature = graph.parts[index].feature
        if (
            feature.aperture_function is not None
            and feature.aperture_function.casefold() == "componentpad"
            and feature.net.casefold() == net.casefold()
        ):
            component_pads.append(index)
    matching: list[int] = []
    for index in component_pads:
        feature_pad = graph.parts[index].feature.pad
        if feature_pad is not None and feature_pad.casefold() != pad.casefold():
            return ()
        matching.append(index)
    feature_ids = {graph.parts[index].feature.feature_id for index in matching}
    if len(feature_ids) != 1:
        return ()
    feature_id = next(iter(feature_ids))
    return tuple(index for index in matching if graph.parts[index].feature.feature_id == feature_id)


def connect_source_native_pads(
    graph: CopperConnectivityGraph,
    drills: tuple[PlatedDrillEvidence, ...],
    authorization: PcbGerberX2NetTieAuthorization,
) -> None:
    """Join full-stack native pads on uniquely matched ComponentPad X2 and PTH hits.

    A source-bound pad observation supplies the exact reference, net, and
    physical centers. A same-net X2 ComponentPad at one center on every copper
    layer plus one full-stack plated Excellon hit establishes the barrel even
    when IPC-D-356 omits that pad record. Colliding or incomplete evidence is
    left unjoined.
    """
    pth_function = ("Plated", "1", str(len(authorization.copper_layers)), "PTH")
    claims: dict[tuple[int, int], list[tuple[PcbPadConnectivityObservation, int, int]]] = (
        defaultdict(list)
    )
    for pad in sorted(authorization.native_pads, key=lambda item: item.pad.casefold()):
        if pad.net is None:
            continue
        for x_nm, y_nm in pad.positions_nm:
            x_mm = x_nm / NANOMETRES_PER_MILLIMETRE
            y_mm = -y_nm / NANOMETRES_PER_MILLIMETRE
            matches = matching_plated_drill_hits(x_mm, y_mm, pth_function, drills)
            if len(matches) != 1:
                continue
            claims[matches[0]].append((pad, x_nm, y_nm))

    for pad_claims in claims.values():
        if len(pad_claims) != 1:
            continue
        pad, x_nm, y_nm = pad_claims[0]
        if pad.net is None:
            continue
        point = make_contact_point(
            x_nm / NANOMETRES_PER_MILLIMETRE,
            -y_nm / NANOMETRES_PER_MILLIMETRE,
        )
        parts: list[int] = []
        for layer_index in range(len(graph.layers)):
            layer_parts = _component_pad_parts_for_layer(
                graph,
                pad.pad,
                pad.net,
                layer_index,
                point,
            )
            if not layer_parts:
                break
            parts.extend(layer_parts)
        else:
            graph.connect_same_net(parts)
