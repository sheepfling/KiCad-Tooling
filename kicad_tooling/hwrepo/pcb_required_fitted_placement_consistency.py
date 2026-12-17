"""Check shared-board constraints across fitted-reference assembly maps."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .pcb_required_fitted_reference_models import PcbRequiredFittedReference


def require_consistent_physical_placements(
    requirements: tuple[PcbRequiredFittedReference, ...],
) -> None:
    """Reject contradictory exact constraints for the same physical reference."""
    known: dict[str, dict[str, object]] = {}
    for item in requirements:
        fields: dict[str, object] = {"footprint": item.footprint}
        if item.expected_side is not None:
            fields["side"] = item.expected_side
        if item.expected_position_nm is not None and not item.position_tolerance_um:
            fields["position"] = item.expected_position_nm
        if (
            item.expected_orientation_microdegrees is not None
            and not item.orientation_tolerance_microdegrees
        ):
            fields["orientation"] = item.expected_orientation_microdegrees
        prior = known.setdefault(item.reference.casefold(), {})
        for field, value in fields.items():
            if field in prior and prior[field] != value:
                raise ValueError(f"Conflicting physical {field} requirements for {item.reference}")
            prior[field] = value
