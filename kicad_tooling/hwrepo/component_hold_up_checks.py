"""Compare constant-current capacitor hold-up against a required duration."""

from math import isfinite

from .component_rating_models import ComponentVoltageRatingRequirement
from .electrical_report_models import ElectricalCheck
from .rating_utilization import exact_measure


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
    duration = (
        exact_measure(envelope.minimum_effective_capacitance_f) * max(voltage_window, 0) / current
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
                f" Parallel current: {envelope.maximum_parallel_current_a:g} A. "
                f"Basis: {envelope.parallel_current_basis}."
                if envelope.maximum_parallel_current_a is not None
                else ""
            )
        ),
        observed=display if isfinite(display) else None,
        unit="s",
    )
