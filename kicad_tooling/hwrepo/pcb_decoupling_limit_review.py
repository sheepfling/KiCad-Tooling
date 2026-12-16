"""Explain failed authored placement limits for one mapped capacitor."""

from __future__ import annotations

from .pcb_decoupling_distance import combined_center_distance_within
from .pcb_decoupling_models import PcbDecouplingCandidateObservation, PcbDecouplingRequirement


def capacitor_limit_issues(
    candidate: PcbDecouplingCandidateObservation, requirement: PcbDecouplingRequirement
) -> tuple[str, ...]:
    """Report exact squared-distance failures for an electrically eligible candidate."""
    if not candidate.eligible:
        return ()
    issues: list[str] = []
    for label, maximum, squared in (
        ("supply-pad", requirement.max_distance_um, candidate.distance_squared_nm2),
        (
            "return-pad",
            requirement.max_return_pad_distance_um,
            candidate.return_pad_distance_squared_nm2,
        ),
        (
            "return-via",
            requirement.max_return_via_distance_um,
            candidate.return_via_distance_squared_nm2,
        ),
    ):
        if maximum is not None and squared is not None and squared > (maximum * 1000) ** 2:
            issues.append(
                f"{candidate.reference} {label} distance squared is {squared} nm^2; "
                f"the project limit is {maximum} um"
            )
    maximum_combined = requirement.max_combined_pad_distance_um
    supply = candidate.distance_squared_nm2
    return_pad = candidate.return_pad_distance_squared_nm2
    if (
        maximum_combined is not None
        and supply is not None
        and return_pad is not None
        and not combined_center_distance_within(supply, return_pad, maximum_combined * 1000)
    ):
        issues.append(
            f"{candidate.reference} combined supply and return center distances exceed "
            f"the project limit of {maximum_combined} um"
        )
    return tuple(issues)
