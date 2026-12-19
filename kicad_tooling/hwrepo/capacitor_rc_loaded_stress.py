"""Bound resistor peaks for a constant-current parallel load during RC charging."""

from math import isfinite

from .component_rating_models import ComponentVoltageRatingRequirement
from .electrical_report_models import ElectricalCheck
from .rating_utilization import exact_measure


def loaded_charge_stress_checks(
    requirement: ComponentVoltageRatingRequirement, base: str, evidence_matches: bool
) -> tuple[ElectricalCheck, ...]:
    charge = requirement.rc_charge
    if charge is None or charge.loaded_stress is None:
        return ()
    stress = charge.loaded_stress
    assert charge.maximum_parallel_load_a is not None
    assert charge.maximum_initial_voltage_v is not None
    load = exact_measure(charge.maximum_parallel_load_a)
    low_r = exact_measure(charge.minimum_series_resistance_ohm)
    high_r = exact_measure(charge.maximum_series_resistance_ohm)
    delta = max(
        exact_measure(charge.maximum_source_voltage_v)
        - exact_measure(charge.minimum_initial_voltage_v),
        abs(
            exact_measure(charge.minimum_source_voltage_v)
            - exact_measure(charge.maximum_initial_voltage_v)
        ),
    )
    # Resistor current moves monotonically from (Vs - Vinitial) / R to the load.
    # The extrema of absolute current, voltage and power occur at an endpoint.
    limits = [
        (
            "peak-power",
            max(delta**2 / low_r, high_r * load**2),
            stress.maximum_peak_power_w,
            "W",
            stress.power_basis,
        ),
    ]
    if stress.maximum_peak_current_a is not None and stress.current_basis is not None:
        limits.append(
            (
                "peak-current",
                max(delta / low_r, load),
                stress.maximum_peak_current_a,
                "A",
                stress.current_basis,
            )
        )
    if stress.maximum_peak_voltage_v is not None and stress.voltage_basis is not None:
        limits.append(
            (
                "peak-voltage",
                max(delta, high_r * load),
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
                    id=f"{base}/rc-loaded-charge-{name}",
                    status="NOT_APPLICABLE",
                    detail="Loaded charge stress was not compared because native evidence differs.",
                )
            )
            continue
        try:
            display = float(value)
        except OverflowError:
            display = float("inf")
        checks.append(
            ElectricalCheck(
                id=f"{base}/rc-loaded-charge-{name}",
                status="PASS" if value <= exact_measure(limit) else "FAIL",
                detail=(
                    f"Constant-load RC resistor {name} bound; allowance {limit:g} {unit}. "
                    f"Rating: {basis}. Load: {charge.parallel_load_basis}. Source: {charge.source_basis}. "
                    f"Resistance: {charge.resistance_basis}."
                ),
                observed=display if isfinite(display) else None,
                unit=unit,
            )
        )
    return tuple(checks)
