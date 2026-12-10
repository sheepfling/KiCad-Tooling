"""Bind IPC-D-356 via contacts to exact native copper-layer transitions."""

from __future__ import annotations

from dataclasses import dataclass
from math import hypot

from .pcb_connectivity_observations import PcbViaObservation
from .pcb_gerber_x2_drill_bindings import (
    DRILL_MATCH_TOLERANCE_MM,
    unique_plated_drill_hit,
)
from .pcb_gerber_x2_errors import IncompleteGerberEvidence
from .pcb_gerber_x2_excellon import PlatedDrillEvidence
from .pcb_gerber_x2_ipc356 import Ipc356Contact
from .pcb_gerber_x2_models import PcbGerberX2NetTieAuthorization

CONTACT_TOLERANCE_MM = DRILL_MATCH_TOLERANCE_MM
NANOMETRES_PER_MILLIMETRE = 1_000_000


@dataclass(frozen=True, slots=True)
class NativeViaSpan:
    """One uniquely matched native via and its inclusive copper-layer indexes."""

    observation: PcbViaObservation
    layer_indexes: tuple[int, ...]


def native_via_layer_indexes(
    via: PcbViaObservation,
    authorization: PcbGerberX2NetTieAuthorization,
) -> tuple[int, ...]:
    layer_indexes = {
        name.casefold(): index for index, name in enumerate(authorization.copper_layers)
    }
    start = layer_indexes.get(via.start_layer.casefold())
    end = layer_indexes.get(via.end_layer.casefold())
    if start is None or end is None or start == end:
        raise IncompleteGerberEvidence("Native via span is outside the authorized copper stack")
    low, high = sorted((start, end))
    outer_layers = {0, len(authorization.copper_layers) - 1}
    endpoint_layers = {start, end}
    if via.kind == "through" and endpoint_layers != outer_layers:
        raise IncompleteGerberEvidence("Native through-via span does not reach both board sides")
    if via.kind == "blind" and len(endpoint_layers & outer_layers) != 1:
        raise IncompleteGerberEvidence("Native blind-via span must reach exactly one board side")
    if via.kind == "buried" and endpoint_layers & outer_layers:
        raise IncompleteGerberEvidence("Native buried-via span must remain inside the board stack")
    if via.kind == "micro" and high - low != 1:
        raise IncompleteGerberEvidence("Native microvia span must connect adjacent copper layers")
    return tuple(range(low, high + 1))


def via_drill_file_function(
    via: PcbViaObservation,
    authorization: PcbGerberX2NetTieAuthorization,
) -> tuple[str, ...]:
    """Return the required source Excellon function for one native via span."""
    indexes = native_via_layer_indexes(via, authorization)
    if via.kind == "through":
        return ("Plated", "1", str(len(authorization.copper_layers)), "PTH")
    # KiCad 10.0.5 emits microvia Excellon hits in the corresponding Blind
    # partial-span filefunction; the source snapshot retains the native type.
    kind = "Buried" if via.kind == "buried" else "Blind"
    return ("Plated", str(indexes[0] + 1), str(indexes[-1] + 1), kind)


def expected_partial_drill_file_functions(
    authorization: PcbGerberX2NetTieAuthorization,
) -> frozenset[tuple[str, ...]]:
    """List the distinct Excellon partial-span files required by native vias."""
    return frozenset(
        via_drill_file_function(via, authorization)
        for via in authorization.native_vias
        if via.kind != "through"
    )


def native_via_drill_index(
    via: PcbViaObservation,
    drills: tuple[PlatedDrillEvidence, ...],
    authorization: PcbGerberX2NetTieAuthorization,
    claimed: set[tuple[int, int]],
) -> tuple[int, int] | None:
    """Bind one native via to its unique matching source-bound Excellon hit."""
    if via.multiplicity != 1:
        raise IncompleteGerberEvidence(
            "Grouped native vias cannot establish one exported plated-via span"
        )
    native_x = via.x_nm / NANOMETRES_PER_MILLIMETRE
    native_y = via.y_nm / NANOMETRES_PER_MILLIMETRE
    return unique_plated_drill_hit(
        native_x,
        -native_y,
        via_drill_file_function(via, authorization),
        drills,
        claimed,
        ambiguous_message="Native via has an ambiguous plated drill assignment",
    )


def resolve_native_via_span(
    contact: Ipc356Contact,
    authorization: PcbGerberX2NetTieAuthorization,
    claimed_ids: set[str],
) -> NativeViaSpan:
    """Resolve a D356 via to one source-bound, unambiguous native via span."""
    matches = tuple(
        via
        for via in authorization.native_vias
        if hypot(
            via.x_nm / NANOMETRES_PER_MILLIMETRE - contact.x_mm,
            via.y_nm / NANOMETRES_PER_MILLIMETRE + contact.y_mm,
        )
        <= CONTACT_TOLERANCE_MM
    )
    if len(matches) != 1:
        raise IncompleteGerberEvidence(
            "IPC-D-356 via must match exactly one source-bound native via coordinate"
        )
    via = matches[0]
    if via.id in claimed_ids:
        raise IncompleteGerberEvidence(
            "IPC-D-356 via contacts ambiguously reuse one native via observation"
        )
    claimed_ids.add(via.id)
    if via.multiplicity != 1:
        raise IncompleteGerberEvidence(
            "Grouped native vias cannot establish one exported plated-via span"
        )
    return NativeViaSpan(via, native_via_layer_indexes(via, authorization))
