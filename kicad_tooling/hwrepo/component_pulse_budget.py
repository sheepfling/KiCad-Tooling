"""Compare reviewed rectangular pulse bounds against component limits."""

from decimal import Decimal
from fractions import Fraction

from .component_rating_models import ComponentPowerRatingRequirement
from .electrical_report_models import ElectricalCheck
from .rating_utilization import fractional_rating_utilization, utilization_text


def component_pulse_checks(
    requirement: ComponentPowerRatingRequirement, base: str, evidence_matches: bool
) -> tuple[ElectricalCheck, ...]:
    """Check peak power and conservative rectangular energy independently."""
    pulse = requirement.pulse_budget
    if pulse is None:
        return ()
    if not evidence_matches:
        kinds = ("duration", "power", "energy") + (
            ("repetition",) if pulse.minimum_repetition_period_s is not None else ()
        )
        return tuple(
            ElectricalCheck(
                id=f"{base}/pulse-{kind}",
                status="NOT_APPLICABLE",
                detail="Pulse limits were not compared because native identity or pins differ.",
            )
            for kind in kinds
        )
    duration_ok = pulse.maximum_pulse_duration_s <= pulse.rated_pulse_duration_s
    duration_check = ElectricalCheck(
        id=f"{base}/pulse-duration",
        status="PASS" if duration_ok else "FAIL",
        detail=(
            f"Pulse duration {pulse.maximum_pulse_duration_s:g} s against reviewed "
            f"rating duration {pulse.rated_pulse_duration_s:g} s. Basis: {pulse.rating_basis}."
        ),
        observed=pulse.maximum_pulse_duration_s,
        unit="s",
    )
    repetition_checks: tuple[ElectricalCheck, ...] = ()
    if pulse.minimum_repetition_period_s is not None:
        rated = pulse.rated_minimum_repetition_period_s
        repetition_checks = (
            ElectricalCheck(
                id=f"{base}/pulse-repetition",
                status="PASS"
                if rated is not None and pulse.minimum_repetition_period_s >= rated
                else "FAIL",
                detail=(
                    f"Minimum operating period {pulse.minimum_repetition_period_s:g} s must meet "
                    f"the reviewed rating period {rated} s. Basis: {pulse.repetition_basis}."
                ),
            ),
        )
    if not duration_ok:
        return (duration_check, *repetition_checks) + tuple(
            ElectricalCheck(
                id=f"{base}/pulse-{kind}",
                status="NOT_APPLICABLE",
                detail="Pulse duration exceeds the reviewed rating duration.",
            )
            for kind in ("power", "energy")
        )
    peak = Fraction(Decimal(str(pulse.maximum_pulse_power_w)))
    duration = Fraction(Decimal(str(pulse.maximum_pulse_duration_s)))
    results: list[ElectricalCheck] = [duration_check, *repetition_checks]
    for kind, stress, allowance, unit in (
        ("power", peak, pulse.allowable_pulse_power_w, "W"),
        ("energy", peak * duration, pulse.allowable_pulse_energy_j, "J"),
    ):
        utilization, passed = fractional_rating_utilization(
            stress, allowance, requirement.maximum_utilization_fraction
        )
        results.append(
            ElectricalCheck(
                id=f"{base}/pulse-{kind}",
                status="PASS" if passed else "FAIL",
                detail=(
                    f"Rectangular pulse {kind} uses {utilization_text(utilization)} of "
                    f"{allowance:g} {unit}; limit {requirement.maximum_utilization_fraction:g}. "
                    f"Peak {pulse.maximum_pulse_power_w:g} W for {pulse.maximum_pulse_duration_s:g} s. "
                    f"Rating basis: {pulse.rating_basis}. Pulse basis: {pulse.pulse_basis}."
                ),
                observed=utilization,
                unit="fraction",
            )
        )
    return tuple(results)
