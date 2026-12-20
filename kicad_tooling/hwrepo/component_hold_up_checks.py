"""Compare constant-current capacitor hold-up against a required duration."""

from math import isfinite

from .component_rating_models import ComponentVoltageRatingRequirement
from .electrical_report_models import ElectricalCheck
from .rating_utilization import exact_measure
from .rc_ratio_logarithm import rc_ratio_logarithm


def hold_up_duration_check(
    requirement: ComponentVoltageRatingRequirement, base: str, evidence_matches: bool
) -> ElectricalCheck | None:
    """Use C delta-V / I for the reviewed constant-current discharge model."""
    envelope = requirement.hold_up_envelope
    if envelope is None:
        return None
    check_id = f"{base}/hold-up-duration"
    if not evidence_matches:
        return ElectricalCheck(
            id=check_id,
            status="NOT_APPLICABLE",
            detail="Hold-up was not compared because native identity or pin evidence differs.",
        )
    voltage_window = exact_measure(envelope.minimum_initial_voltage_v) - exact_measure(
        envelope.minimum_final_voltage_v
    )
    current = exact_measure(envelope.maximum_load_current_a) + exact_measure(
        envelope.maximum_parallel_current_a or 0
    )
    if envelope.maximum_series_resistance_ohm is not None:
        voltage_window -= current * exact_measure(envelope.maximum_series_resistance_ohm)
    capacitance = exact_measure(envelope.minimum_effective_capacitance_f)
    conductance = envelope.maximum_leakage_conductance_s
    if conductance is None:
        duration = capacitance * max(voltage_window, 0) / current
    else:
        g = exact_measure(conductance)
        initial = exact_measure(envelope.minimum_initial_voltage_v)
        final = initial - voltage_window
        duration = (
            rc_ratio_logarithm((current + g * initial) / (current + g * final), capacitance / g)
            if voltage_window > 0
            else exact_measure(0)
        )

    try:
        display = float(duration)
    except OverflowError:
        display = float("inf")
    return ElectricalCheck(
        id=check_id,
        status="PASS" if duration >= exact_measure(envelope.required_duration_s) else "FAIL",
        detail=(
            f"Constant-current hold-up from {envelope.minimum_initial_voltage_v:g} V to "
            f"{envelope.minimum_final_voltage_v:g} V with {envelope.minimum_effective_capacitance_f:g} F "
            f"and {envelope.maximum_load_current_a:g} A must last {envelope.required_duration_s:g} s. "
            f"Capacitance: {envelope.capacitance_basis}. Load: {envelope.load_basis}. "
            f"Voltage: {envelope.voltage_basis}."
            + (
                f" Series resistance: {envelope.maximum_series_resistance_ohm:g} ohm. "
                f"Basis: {envelope.series_resistance_basis}."
                if envelope.maximum_series_resistance_ohm is not None
                else ""
            )
            + (
                f" Leakage conductance: {conductance:g} S. "
                f"Basis: {envelope.leakage_conductance_basis}."
                if conductance is not None
                else ""
            )
            + (
                f" Parallel current: {envelope.maximum_parallel_current_a:g} A. "
                f"Basis: {envelope.parallel_current_basis}."
                if envelope.maximum_parallel_current_a is not None
                else ""
            )
        ),
        observed=display if isfinite(display) else None,
        unit="s",
    )
