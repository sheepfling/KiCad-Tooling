"""Compare ideal constant-power capacitor hold-up with a duration target."""

from math import isfinite

from .component_rating_models import ComponentVoltageRatingRequirement
from .electrical_report_models import ElectricalCheck
from .rating_utilization import exact_measure
from .rc_ratio_logarithm import rc_ratio_logarithm


def constant_power_hold_up_check(
    requirement: ComponentVoltageRatingRequirement, base: str, evidence_matches: bool
) -> ElectricalCheck | None:
    """Use usable capacitor energy and a conservative conversion efficiency."""
    envelope = requirement.constant_power_hold_up
    if envelope is None:
        return None
    check_id = f"{base}/constant-power-hold-up"
    if not evidence_matches:
        return ElectricalCheck(
            id=check_id,
            status="NOT_APPLICABLE",
            detail="Constant-power hold-up was not compared because native identity or pin evidence differs.",
        )
    voltage_squared = (
        exact_measure(envelope.minimum_initial_voltage_v) ** 2
        - exact_measure(envelope.minimum_final_voltage_v) ** 2
    )
    capacitance = exact_measure(envelope.minimum_effective_capacitance_f)
    input_power = (
        exact_measure(envelope.maximum_load_power_w)
        + exact_measure(envelope.maximum_parallel_power_w or 0)
    ) / exact_measure(envelope.minimum_efficiency)
    conductance = envelope.maximum_leakage_conductance_s
    if conductance is None:
        duration = capacitance * voltage_squared / (2 * input_power)
    else:
        g = exact_measure(conductance)
        initial = exact_measure(envelope.minimum_initial_voltage_v)
        final = exact_measure(envelope.minimum_final_voltage_v)
        duration = rc_ratio_logarithm(
            (input_power + g * initial**2) / (input_power + g * final**2), capacitance / (2 * g)
        )

    try:
        display = float(duration)
    except OverflowError:
        display = float("inf")
    return ElectricalCheck(
        id=check_id,
        status="PASS" if duration >= exact_measure(envelope.required_duration_s) else "FAIL",
        detail=(
            f"Constant-power hold-up from {envelope.minimum_initial_voltage_v:g} V to "
            f"{envelope.minimum_final_voltage_v:g} V at {envelope.maximum_load_power_w:g} W "
            f"and minimum efficiency {envelope.minimum_efficiency:g} must last {envelope.required_duration_s:g} s. "
            f"Capacitance: {envelope.capacitance_basis}. Load: {envelope.load_basis}. "
            f"Voltage: {envelope.voltage_basis}. Efficiency: {envelope.efficiency_basis}."
            + (
                f" Leakage conductance: {conductance:g} S. "
                f"Basis: {envelope.leakage_conductance_basis}."
                if conductance is not None
                else ""
            )
            + (
                f" Parallel power: {envelope.maximum_parallel_power_w:g} W. "
                f"Basis: {envelope.parallel_power_basis}."
                if envelope.maximum_parallel_power_w is not None
                else ""
            )
        ),
        observed=display if isfinite(display) else None,
        unit="s",
    )
