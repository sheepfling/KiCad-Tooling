"""Reconcile relative distances for the same physical footprint pair."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .pcb_required_fitted_reference_models import PcbRequiredFittedReference


def require_consistent_anchor_distances(
    requirements: tuple[PcbRequiredFittedReference, ...],
) -> None:
    """Reject disjoint inclusive ranges, including reversed reference pairs."""
    bounds: dict[tuple[str, str], tuple[int, int]] = {}
    for requirement in requirements:
        anchor = requirement.placement_anchor
        if anchor is None:
            continue
        first, second = sorted((requirement.reference.casefold(), anchor.reference.casefold()))
        key = (first, second)
        lower, upper = bounds.get(key, (0, anchor.maximum_distance_um))
        lower = max(lower, anchor.minimum_distance_um)
        upper = min(upper, anchor.maximum_distance_um)
        if lower > upper:
            raise ValueError(f"Conflicting physical anchor distances for {first} and {second}")
        bounds[key] = lower, upper
