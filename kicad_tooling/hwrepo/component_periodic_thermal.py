"""Check a reviewed peak thermal impedance bound for a periodic pulse train."""

from fractions import Fraction

from .component_rating_models import ComponentPowerRatingRequirement
from .electrical_report_models import ElectricalCheck
from .rating_utilization import exact_measure, finite_fraction_display


def periodic_thermal_checks(
    requirement: ComponentPowerRatingRequirement, base: str
) -> tuple[ElectricalCheck, ...]:
    """Apply a periodic bound only to a matching authored pulse train."""
    thermal = requirement.transient_thermal
    periodic = thermal.periodic if thermal is not None else None
    if thermal is None or periodic is None:
        return ()
    pulse = requirement.pulse_budget
    period = pulse.minimum_repetition_period_s if pulse is not None else None
    scope = (
        period is not None
        and period >= periodic.minimum_valid_period_s
        and period >= thermal.maximum_pulse_duration_s
        and thermal.maximum_pulse_duration_s <= periodic.maximum_valid_duration_s
        and thermal.maximum_pulse_duration_s <= thermal.impedance_valid_duration_s
    )
    if scope and period is not None and periodic.minimum_valid_off_time_s is not None:
        off_time = exact_measure(period) - exact_measure(thermal.maximum_pulse_duration_s)
        scope = off_time >= exact_measure(periodic.minimum_valid_off_time_s)
    scope_id, temperature_id = f"{base}/transient-thermal-scope", f"{base}/transient-thermal"
    if not scope:
        return (
            ElectricalCheck(
                id=scope_id, status="FAIL", detail="Pulse train exceeds or lacks periodic scope."
            ),
            ElectricalCheck(
                id=temperature_id,
                status="NOT_APPLICABLE",
                detail="No applicable periodic impedance bound.",
            ),
        )
    temperature = Fraction(str(thermal.initial_component_temperature_c)) + exact_measure(
        thermal.maximum_pulse_power_w
    ) * exact_measure(periodic.maximum_peak_impedance_c_per_w)
    return (
        ElectricalCheck(
            id=scope_id, status="PASS", detail=f"Reviewed periodic scope matches. {periodic.basis}."
        ),
        ElectricalCheck(
            id=temperature_id,
            status="PASS"
            if temperature <= Fraction(str(thermal.maximum_component_temperature_c))
            else "FAIL",
            detail=(
                f"Initial temperature plus periodic peak rise gives {temperature} C versus "
                f"{thermal.maximum_component_temperature_c:g} C. Basis: {periodic.basis}."
            ),
            observed=finite_fraction_display(temperature),
            unit="C",
        ),
    )
