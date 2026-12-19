"""Reject contradictory reviewed identities for one return component."""

from collections.abc import Iterable

from .pcb_return_identity_models import PcbReturnSchematicIdentity


def validate_return_identity_consistency(
    identities: Iterable[tuple[str, PcbReturnSchematicIdentity]],
) -> None:
    """Require one symbol and part ID for each mapped component reference."""
    by_reference: dict[str, tuple[str, str]] = {}
    for pin, identity in identities:
        reference = pin.rsplit(".", 1)[0].casefold()
        expected = identity.symbol, identity.part_id
        if reference in by_reference and by_reference[reference] != expected:
            raise ValueError("Mapped return identities must agree for each component reference")
        by_reference[reference] = expected
