"""Filter native connected vias by project-authored kind and layer span."""

from .pcb_connectivity_observations import PcbViaObservation
from .pcb_decoupling_models import PcbDecouplingViaKind


def via_in_scope(
    via: PcbViaObservation,
    kinds: tuple[PcbDecouplingViaKind, ...] | None,
    spans: tuple[tuple[str, str], ...] | None,
) -> bool:
    """Compare endpoint layer pairs without depending on native layer order."""
    return (kinds is None or via.kind in kinds) and (
        spans is None
        or frozenset((via.start_layer.casefold(), via.end_layer.casefold()))
        in {frozenset(layer.casefold() for layer in span) for span in spans}
    )
