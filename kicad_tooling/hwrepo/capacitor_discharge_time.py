"""Bound ideal resistor-capacitor discharge time."""

from decimal import Decimal, localcontext
from math import isfinite

from .component_rating_models import ComponentVoltageRatingRequirement
from .electrical_report_models import ElectricalCheck
from .rc_log_precision import rc_log_precision


def discharge_time_check(
    requirement: ComponentVoltageRatingRequirement, base: str, evidence_matches: bool
) -> ElectricalCheck | None:
    envelope = requirement.discharge_time
    if envelope is None:
        return None
    check_id = f"{base}/discharge-time"
    if not evidence_matches:
        return ElectricalCheck(
            id=check_id,
            status="NOT_APPLICABLE",
            detail="Discharge time was not compared because native identity, pins or mapped path differ.",
        )
    # Keep logarithm precision independent of the caller's decimal context.
    with localcontext() as context:
        context.prec = 60
        cap, resistance, initial, target, allowed = (
            Decimal(str(value))
            for value in (
                envelope.maximum_effective_capacitance_f,
                envelope.maximum_discharge_resistance_ohm,
                envelope.maximum_initial_voltage_v,
                envelope.target_voltage_v,
                envelope.allowable_duration_s,
            )
        )
        context.prec = rc_log_precision(initial, target)
        duration = cap * resistance * (initial / target).ln()
        passed = duration <= allowed
    display = float(duration)
    return ElectricalCheck(
        id=check_id,
        status="PASS" if passed else "FAIL",
        detail=(
            f"Ideal RC discharge from {envelope.maximum_initial_voltage_v:g} V to "
            f"{envelope.target_voltage_v:g} V must finish within {envelope.allowable_duration_s:g} s. "
            f"Capacitance: {envelope.capacitance_basis}. Resistance: {envelope.resistance_basis}. "
            f"Voltage: {envelope.voltage_basis}. Duration: {envelope.duration_basis}."
        ),
        observed=display if isfinite(display) else None,
        unit="s",
    )
