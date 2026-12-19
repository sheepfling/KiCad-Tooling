"""Filter native connected vias by project-authored kind and layer span."""

from .pcb_connectivity_observations import PcbViaObservation
from .pcb_decoupling_models import PcbDecouplingViaKind


def via_in_scope(
    via: PcbViaObservation,
    kinds: tuple[PcbDecouplingViaKind, ...] | None,
    spans: tuple[tuple[str, str], ...] | None,
    mounting_side: str | None = None,
) -> bool:
    """Compare endpoint layer pairs without depending on native layer order."""
    endpoints = frozenset((via.start_layer.casefold(), via.end_layer.casefold()))
    return (
        (mounting_side is None or mounting_side.casefold() in endpoints)
        and (kinds is None or via.kind in kinds)
        and (
            spans is None
            or endpoints in {frozenset(layer.casefold() for layer in span) for span in spans}
        )
    )
