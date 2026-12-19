"""Screen single-pulse temperature rise using reviewed impedance bounds."""

from fractions import Fraction
from math import isfinite

from .component_periodic_thermal import periodic_thermal_checks
from .component_rating_models import ComponentPowerRatingRequirement
from .component_transient_initial import transient_initial_check
from .electrical_report_models import ElectricalCheck


def transient_thermal_checks(
    requirement: ComponentPowerRatingRequirement, base: str, evidence_matches: bool
) -> tuple[ElectricalCheck, ...]:
    thermal = requirement.transient_thermal
    if thermal is None:
        return ()
    scope_id, temperature_id = f"{base}/transient-thermal-scope", f"{base}/transient-thermal"
    initial = transient_initial_check(requirement, base, evidence_matches)
    linked = (initial,) if initial is not None else ()
    if not evidence_matches:
        return linked + tuple(
            ElectricalCheck(id=key, status="NOT_APPLICABLE", detail="Native part or pins differ.")
            for key in (scope_id, temperature_id)
        )
    if initial is not None and initial.status != "PASS":
        return linked + (
            ElectricalCheck(
                id=scope_id,
                status="FAIL",
                detail="The transient initial bound does not cover the linked steady state.",
            ),
            ElectricalCheck(
                id=temperature_id,
                status="NOT_APPLICABLE",
                detail="A valid initial temperature bound is required.",
            ),
        )
    if thermal.periodic is not None:
        return linked + periodic_thermal_checks(requirement, base)
    repeated = requirement.pulse_budget is not None and (
        requirement.pulse_budget.minimum_repetition_period_s is not None
    )
    scope = thermal.maximum_pulse_duration_s <= thermal.impedance_valid_duration_s and not repeated
    if not scope:
        return linked + (
            ElectricalCheck(
                id=scope_id,
                status="FAIL",
                detail="Single-pulse impedance does not cover the duration or a repeated pulse train.",
            ),
            ElectricalCheck(
                id=temperature_id, status="NOT_APPLICABLE", detail="No applicable impedance bound."
            ),
        )
    temperature = Fraction(str(thermal.initial_component_temperature_c)) + (
        Fraction(str(thermal.maximum_pulse_power_w))
        * Fraction(str(thermal.maximum_thermal_impedance_c_per_w))
    )
    try:
        display = float(temperature)
    except OverflowError:
        display = float("inf")
    return linked + (
        ElectricalCheck(
            id=scope_id,
            status="PASS",
            detail=f"Single-pulse duration is within the reviewed impedance scope. {thermal.impedance_basis}.",
        ),
        ElectricalCheck(
            id=temperature_id,
            status="PASS"
            if temperature <= Fraction(str(thermal.maximum_component_temperature_c))
            else "FAIL",
            detail=(
                f"Initial temperature plus pulse power times thermal impedance gives {temperature} C "
                f"versus {thermal.maximum_component_temperature_c:g} C. "
                f"Initial basis: {thermal.initial_temperature_basis}. Pulse: {thermal.pulse_basis}."
            ),
            observed=display if isfinite(display) else None,
            unit="C",
        ),
    )
