"""Bound initial resistor power and full capacitor discharge energy."""

from math import isfinite

from .component_rating_models import ComponentVoltageRatingRequirement
from .electrical_report_models import ElectricalCheck
from .rating_utilization import exact_measure


def discharge_stress_checks(
    requirement: ComponentVoltageRatingRequirement, base: str, evidence_matches: bool
) -> tuple[ElectricalCheck, ...]:
    envelope = requirement.discharge_time
    if envelope is None or envelope.stress is None:
        return ()
    stress = envelope.stress
    voltage = exact_measure(envelope.maximum_initial_voltage_v)
    power = voltage**2 / exact_measure(stress.minimum_resistance_ohm)
    energy = exact_measure(envelope.maximum_effective_capacitance_f) * voltage**2 / 2
    checks: list[ElectricalCheck] = []
    limits = [
        ("discharge-peak-power", power, stress.allowable_peak_power_w, "W", stress.power_basis),
        ("discharge-energy", energy, stress.allowable_pulse_energy_j, "J", stress.energy_basis),
    ]
    if stress.allowable_peak_current_a is not None and stress.current_basis is not None:
        current = voltage / exact_measure(stress.minimum_resistance_ohm)
        limits.append(
            (
                "discharge-peak-current",
                current,
                stress.allowable_peak_current_a,
                "A",
                stress.current_basis,
            )
        )
    if stress.allowable_peak_voltage_v is not None and stress.voltage_basis is not None:
        limits.append(
            (
                "discharge-peak-voltage",
                voltage,
                stress.allowable_peak_voltage_v,
                "V",
                stress.voltage_basis,
            )
        )
    if (
        stress.minimum_repetition_period_s is not None
        and stress.allowable_average_power_w is not None
        and stress.average_power_basis is not None
    ):
        average = energy / exact_measure(stress.minimum_repetition_period_s)
        limits.append(
            (
                "discharge-average-power",
                average,
                stress.allowable_average_power_w,
                "W",
                stress.average_power_basis,
            )
        )
    for name, value, limit, unit, basis in limits:
        if not evidence_matches:
            checks.append(
                ElectricalCheck(
                    id=f"{base}/{name}",
                    status="NOT_APPLICABLE",
                    detail="Discharge stress was not compared because native evidence differs.",
                )
            )
            continue
        try:
            display = float(value)
        except OverflowError:
            display = float("inf")
        checks.append(
            ElectricalCheck(
                id=f"{base}/{name}",
                status="PASS" if value <= exact_measure(limit) else "FAIL",
                detail=(
                    f"Conservative {name} bound is {display:.6g} {unit}; allowance {limit:g} {unit}. "
                    f"Rating basis: {basis}. Resistance: {stress.resistance_basis}. "
                    f"Voltage: {envelope.voltage_basis}. Capacitance: {envelope.capacitance_basis}."
                    + (
                        f" Repetition: {stress.repetition_basis}."
                        if name == "discharge-average-power"
                        else ""
                    )
                ),
                observed=display if isfinite(display) else None,
                unit=unit,
            )
        )
    return tuple(checks)
