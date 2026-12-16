"""Compare reviewed capacitor ripple-current bounds with sourced allowances."""

from .component_rating_models import ComponentVoltageRatingRequirement
from .electrical_report_models import ElectricalCheck
from .rating_utilization import rating_utilization, utilization_text


def ripple_current_check(
    requirement: ComponentVoltageRatingRequirement, base: str, evidence_matches: bool
) -> ElectricalCheck | None:
    """Return the optional RMS ripple check after exact component matching."""
    stress = requirement.maximum_expected_ripple_current_a_rms
    allowance = requirement.ripple_allowable_current_a_rms
    if stress is None or allowance is None:
        return None
    check_id = f"{base}/ripple-current"
    if not evidence_matches:
        return ElectricalCheck(
            id=check_id,
            status="NOT_APPLICABLE",
            detail="Ripple current was not compared because native identity or pins differ.",
        )
    utilization, passed = rating_utilization(
        stress, allowance, requirement.maximum_utilization_fraction
    )
    return ElectricalCheck(
        id=check_id,
        status="PASS" if passed else "FAIL",
        detail=(
            f"{stress:g} A RMS ripple uses {utilization_text(utilization)} of the "
            f"{allowance:g} A RMS reviewed allowance; limit "
            f"{requirement.maximum_utilization_fraction:g}. Source: {requirement.ripple_rating_source} "
            f"({requirement.ripple_rating_conditions}). Basis: {requirement.ripple_current_basis}."
        ),
        observed=utilization,
        unit="fraction",
    )
