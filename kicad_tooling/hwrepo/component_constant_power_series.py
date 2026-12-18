"""Conservative constant-power hold-up bound with series resistance."""

from math import isfinite

from .component_rating_models import ComponentVoltageRatingRequirement
from .electrical_report_models import ElectricalCheck
from .rating_utilization import exact_measure


def constant_power_series_check(
    requirement: ComponentVoltageRatingRequirement, base: str, evidence_matches: bool
) -> ElectricalCheck | None:
    """Bound duration using maximum input current and resistive dissipation."""
    envelope = requirement.constant_power_hold_up
    if envelope is None or envelope.maximum_series_resistance_ohm is None:
        return None
    check_id = f"{base}/constant-power-series-hold-up"
    if not evidence_matches:
        return ElectricalCheck(
            id=check_id,
            status="NOT_APPLICABLE",
            detail="Series hold-up was not compared because native identity or pins differ.",
        )
    resistance = exact_measure(envelope.maximum_series_resistance_ohm)
    input_power = (
        exact_measure(envelope.maximum_load_power_w)
        + exact_measure(envelope.maximum_parallel_power_w or 0)
    ) / exact_measure(envelope.minimum_efficiency)
    cutoff = exact_measure(envelope.minimum_final_voltage_v)
    initial = exact_measure(envelope.minimum_initial_voltage_v)
    current_bound = input_power / cutoff
    internal_cutoff = cutoff + current_bound * resistance
    # A constant-power load has no stable high-voltage operating point below
    # the maximum-power boundary. Treat that case as having no guaranteed time.
    if cutoff * cutoff < input_power * resistance or initial <= internal_cutoff:
        duration = exact_measure(0)
    else:
        duration = (
            exact_measure(envelope.minimum_effective_capacitance_f)
            * (initial * initial - internal_cutoff * internal_cutoff)
            / (2 * (input_power + current_bound * current_bound * resistance))
        )
    try:
        display = float(duration)
    except OverflowError:
        display = float("inf")
    return ElectricalCheck(
        id=check_id,
        status="PASS" if duration >= exact_measure(envelope.required_duration_s) else "FAIL",
        detail=(
            f"Conservative constant-power hold-up bound with {envelope.maximum_series_resistance_ohm:g} "
            f"ohm series resistance must reach {envelope.required_duration_s:g} s. "
            f"Resistance basis: {envelope.series_resistance_basis}. "
            "Initial voltage is capacitor internal voltage and cutoff is load terminal voltage. "
            f"Capacitance: {envelope.capacitance_basis}. Load: {envelope.load_basis}. "
            f"Voltage: {envelope.voltage_basis}. Efficiency: {envelope.efficiency_basis}."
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
