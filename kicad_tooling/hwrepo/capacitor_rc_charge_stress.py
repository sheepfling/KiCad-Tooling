"""Bound resistor stress during an ideal, unloaded RC charge."""

from fractions import Fraction
from math import isfinite

from .component_rating_models import ComponentVoltageRatingRequirement
from .electrical_report_models import ElectricalCheck
from .rating_utilization import exact_measure


def rc_charge_stress_checks(
    requirement: ComponentVoltageRatingRequirement, base: str, evidence_matches: bool
) -> tuple[ElectricalCheck, ...]:
    charge = requirement.rc_charge
    if charge is None or charge.stress is None:
        return ()
    stress = charge.stress
    delta = max(
        exact_measure(charge.maximum_source_voltage_v)
        - exact_measure(charge.minimum_initial_voltage_v),
        (
            exact_measure(charge.maximum_initial_voltage_v)
            - exact_measure(charge.minimum_source_voltage_v)
        )
        if charge.maximum_initial_voltage_v is not None
        else Fraction(0),
    )
    power = delta**2 / exact_measure(charge.minimum_series_resistance_ohm)
    energy = exact_measure(charge.maximum_capacitance_f) * delta**2 / 2
    checks: list[ElectricalCheck] = []
    limits = [
        ("rc-charge-peak-power", power, stress.allowable_peak_power_w, "W", stress.power_basis),
        ("rc-charge-energy", energy, stress.allowable_pulse_energy_j, "J", stress.energy_basis),
    ]
    if stress.allowable_peak_current_a is not None and stress.current_basis is not None:
        limits.append(
            (
                "rc-charge-peak-current",
                delta / exact_measure(charge.minimum_series_resistance_ohm),
                stress.allowable_peak_current_a,
                "A",
                stress.current_basis,
            )
        )
    if stress.allowable_peak_voltage_v is not None and stress.voltage_basis is not None:
        limits.append(
            (
                "rc-charge-peak-voltage",
                delta,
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
        limits.append(
            (
                "rc-charge-average-power",
                energy / exact_measure(stress.minimum_repetition_period_s),
                stress.allowable_average_power_w,
                "W",
                f"{stress.average_power_basis}; repetition: {stress.repetition_basis}",
            )
        )
    for name, value, limit, unit, basis in limits:
        if not evidence_matches:
            checks.append(
                ElectricalCheck(
                    id=f"{base}/{name}",
                    status="NOT_APPLICABLE",
                    detail="Charge stress was not compared because native evidence differs.",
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
                    f"Conservative ideal RC {name} bound; allowance {limit:g} {unit}. "
                    f"Rating: {basis}. Source: {charge.source_basis}. "
                    f"Resistance: {charge.resistance_basis}. Capacitance: {charge.capacitance_basis}."
                ),
                observed=display if isfinite(display) else None,
                unit=unit,
            )
        )
    return tuple(checks)
