"""Compare a reviewed rectangular pulse train with declared average power."""

from decimal import Decimal
from fractions import Fraction
from math import isfinite

from .component_rating_models import ComponentPowerRatingRequirement
from .electrical_report_models import ElectricalCheck


def pulse_average_check(
    requirement: ComponentPowerRatingRequirement, base: str, evidence_matches: bool
) -> ElectricalCheck | None:
    """Bound average power using maximum pulse energy and minimum period."""
    pulse = requirement.pulse_budget
    if pulse is None or pulse.minimum_repetition_period_s is None:
        return None
    check_id = f"{base}/pulse-average"
    if not evidence_matches:
        return ElectricalCheck(
            id=check_id,
            status="NOT_APPLICABLE",
            detail="Pulse average was not compared because native identity or pins differ.",
        )
    peak = Fraction(Decimal(str(pulse.maximum_pulse_power_w)))
    duration = Fraction(Decimal(str(pulse.maximum_pulse_duration_s)))
    period = Fraction(Decimal(str(pulse.minimum_repetition_period_s)))
    average = peak * duration / period
    declared = Fraction(Decimal(str(requirement.maximum_expected_power_w)))
    try:
        display = float(average)
    except OverflowError:
        display = float("inf")
    return ElectricalCheck(
        id=check_id,
        status="PASS" if average <= declared else "FAIL",
        detail=(
            f"Rectangular pulses of {pulse.maximum_pulse_power_w:g} W for "
            f"{pulse.maximum_pulse_duration_s:g} s at a minimum period of "
            f"{pulse.minimum_repetition_period_s:g} s must fit the declared "
            f"{requirement.maximum_expected_power_w:g} W average envelope. "
            f"Repetition basis: {pulse.repetition_basis}."
        ),
        observed=display if isfinite(display) else None,
        unit="W",
    )
