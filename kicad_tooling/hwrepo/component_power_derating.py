"""Evaluate reviewed power derating without extrapolating a rating curve."""

from fractions import Fraction

from .component_power_derating_models import ComponentPowerDerating
from .component_rating_models import ComponentPowerRatingRequirement
from .electrical_report_models import ElectricalCheck


def derated_power_at_temperature(curve: ComponentPowerDerating) -> Fraction | None:
    """Interpolate exact decimal inputs at the maximum reviewed temperature."""
    temperature = Fraction(str(curve.maximum_operating_temperature_c))
    for left, right in zip(curve.points, curve.points[1:], strict=False):
        low, high = Fraction(str(left.temperature_c)), Fraction(str(right.temperature_c))
        if low <= temperature <= high:
            start, end = (
                Fraction(str(left.allowable_power_w)),
                Fraction(str(right.allowable_power_w)),
            )
            return start + (end - start) * (temperature - low) / (high - low)
    return None


def component_power_derating_checks(
    requirement: ComponentPowerRatingRequirement, base: str, evidence_matches: bool
) -> tuple[ElectricalCheck, ...]:
    """Compare stress against the curve and the independently authored power cap."""
    curve = requirement.power_derating
    if curve is None:
        return ()
    scope_id, power_id = f"{base}/derating-scope", f"{base}/derating-power"
    allowable = derated_power_at_temperature(curve) if evidence_matches else None
    if allowable is None:
        return (
            ElectricalCheck(
                id=scope_id,
                status="FAIL" if evidence_matches else "NOT_APPLICABLE",
                detail="Temperature is outside the reviewed curve or native part identity does not match.",
            ),
            ElectricalCheck(
                id=power_id, status="NOT_APPLICABLE", detail="No applicable derating bound."
            ),
        )
    limit = min(allowable, Fraction(str(requirement.derated_allowable_power_w)))
    limit *= Fraction(str(requirement.maximum_utilization_fraction))
    passes = Fraction(str(requirement.maximum_expected_power_w)) <= limit
    return (
        ElectricalCheck(
            id=scope_id,
            status="PASS",
            detail=f"Temperature is within the reviewed curve. Basis: {curve.temperature_basis}.",
        ),
        ElectricalCheck(
            id=power_id,
            status="PASS" if passes else "FAIL",
            detail=(
                f"Expected {requirement.maximum_expected_power_w:g} W versus effective "
                f"derated limit {limit} W. Curve: {curve.curve_basis}."
            ),
        ),
    )
