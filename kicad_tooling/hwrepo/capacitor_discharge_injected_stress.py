"""Bound bleed resistor peaks with persistent constant-current injection."""

from math import isfinite

from .component_rating_models import ComponentVoltageRatingRequirement
from .electrical_report_models import ElectricalCheck
from .rating_utilization import exact_measure


def injected_discharge_stress_checks(
    requirement: ComponentVoltageRatingRequirement, base: str, evidence_matches: bool
) -> tuple[ElectricalCheck, ...]:
    envelope = requirement.discharge_time
    if envelope is None or envelope.injected_stress is None:
        return ()
    stress = envelope.injected_stress
    assert envelope.injection is not None
    voltage = exact_measure(envelope.maximum_initial_voltage_v)
    injection = exact_measure(envelope.injection.maximum_current_a)
    low_r = exact_measure(stress.minimum_resistance_ohm)
    high_r = exact_measure(envelope.maximum_discharge_resistance_ohm)
    limits = [
        (
            "peak-power",
            max(voltage**2 / low_r, injection**2 * high_r),
            stress.maximum_peak_power_w,
            "W",
            stress.power_basis,
        )
    ]
    if stress.maximum_peak_current_a is not None and stress.current_basis is not None:
        limits.append(
            (
                "peak-current",
                max(voltage / low_r, injection),
                stress.maximum_peak_current_a,
                "A",
                stress.current_basis,
            )
        )
    if stress.maximum_peak_voltage_v is not None and stress.voltage_basis is not None:
        limits.append(
            (
                "peak-voltage",
                max(voltage, injection * high_r),
                stress.maximum_peak_voltage_v,
                "V",
                stress.voltage_basis,
            )
        )
    checks: list[ElectricalCheck] = []
    for name, value, limit, unit, basis in limits:
        if not evidence_matches:
            checks.append(
                ElectricalCheck(
                    id=f"{base}/discharge-injected-{name}",
                    status="NOT_APPLICABLE",
                    detail="Injected discharge stress was not compared because native evidence differs.",
                )
            )
            continue
        try:
            display = float(value)
        except OverflowError:
            display = float("inf")
        checks.append(
            ElectricalCheck(
                id=f"{base}/discharge-injected-{name}",
                status="PASS" if value <= exact_measure(limit) else "FAIL",
                detail=(
                    f"Constant-injection discharge {name} bound; allowance {limit:g} {unit}. "
                    f"Rating: {basis}. Injection: {envelope.injection.basis}. Resistance: {stress.resistance_basis}."
                ),
                observed=display if isfinite(display) else None,
                unit=unit,
            )
        )
    return tuple(checks)
