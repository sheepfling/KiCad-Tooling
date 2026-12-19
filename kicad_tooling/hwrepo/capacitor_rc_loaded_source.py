"""Screen forward source peaks for an ideal constant-load RC charge."""

from math import isfinite

from .capacitor_rc_charge_models import CapacitorRcCharge
from .electrical_report_models import ElectricalCheck
from .rating_utilization import exact_measure


def loaded_source_peak_checks(
    charge: CapacitorRcCharge, base: str, evidence_matches: bool
) -> tuple[ElectricalCheck, ...]:
    peaks = charge.loaded_source_peaks
    if peaks is None:
        return ()
    assert charge.maximum_parallel_load_a is not None
    source = exact_measure(charge.maximum_source_voltage_v)
    initial = exact_measure(charge.minimum_initial_voltage_v)
    resistance = exact_measure(charge.minimum_series_resistance_ohm)
    current = max((source - initial) / resistance, exact_measure(charge.maximum_parallel_load_a))
    limits = [
        ("forward-current", current, peaks.maximum_forward_current_a, "A", peaks.current_basis)
    ]
    if peaks.maximum_forward_power_w is not None and peaks.power_basis is not None:
        limits.append(
            (
                "forward-power",
                source * current,
                peaks.maximum_forward_power_w,
                "W",
                peaks.power_basis,
            )
        )
    checks: list[ElectricalCheck] = []
    for name, value, limit, unit, basis in limits:
        if not evidence_matches:
            checks.append(
                ElectricalCheck(
                    id=f"{base}/rc-loaded-source-{name}",
                    status="NOT_APPLICABLE",
                    detail="Loaded source peaks were not compared because native evidence differs.",
                )
            )
            continue
        try:
            display = float(value)
        except OverflowError:
            display = float("inf")
        checks.append(
            ElectricalCheck(
                id=f"{base}/rc-loaded-source-{name}",
                status="PASS" if value <= exact_measure(limit) else "FAIL",
                detail=(
                    f"Constant-load RC source {name} bound; allowance {limit:g} {unit}. "
                    f"Rating: {basis}. Load: {charge.parallel_load_basis}. "
                    f"Source: {charge.source_basis}. Resistance: {charge.resistance_basis}."
                ),
                observed=display if isfinite(display) else None,
                unit=unit,
            )
        )
    return tuple(checks)
