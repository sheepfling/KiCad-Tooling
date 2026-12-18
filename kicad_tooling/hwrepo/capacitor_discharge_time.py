"""Bound ideal resistor-capacitor discharge time."""

from fractions import Fraction
from math import isfinite

from .component_rating_models import ComponentVoltageRatingRequirement
from .electrical_report_models import ElectricalCheck
from .rating_utilization import exact_measure
from .rc_ratio_logarithm import rc_ratio_logarithm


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
    cap, resistance, initial, target, allowed = (
        exact_measure(value)
        for value in (
            envelope.maximum_effective_capacitance_f,
            envelope.maximum_discharge_resistance_ohm,
            envelope.maximum_initial_voltage_v,
            envelope.target_voltage_v,
            envelope.allowable_duration_s,
        )
    )
    injection = (
        exact_measure(envelope.injection.maximum_current_a) if envelope.injection else Fraction(0)
    )
    equilibrium = injection * resistance
    if equilibrium >= target:
        return ElectricalCheck(
            id=check_id,
            status="FAIL",
            detail=(
                "Persistent injection prevents reaching the discharge target in finite time. "
                f"Injection basis: {envelope.injection.basis if envelope.injection else '<none>'}."
            ),
            unit="s",
        )
    duration = rc_ratio_logarithm(
        (initial - equilibrium) / (target - equilibrium), cap * resistance
    )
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
            + (f" Injection: {envelope.injection.basis}." if envelope.injection else "")
        ),
        observed=display if isfinite(display) else None,
        unit="s",
    )
