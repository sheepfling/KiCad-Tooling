"""Bound initial current and time to target for an ideal RC charge."""

from math import isfinite

from .capacitor_rc_charge_reverse import charge_reverse_current_check
from .component_rating_models import ComponentVoltageRatingRequirement
from .electrical_report_models import ElectricalCheck
from .rating_utilization import exact_measure
from .rc_ratio_logarithm import rc_ratio_logarithm


def rc_charge_checks(
    requirement: ComponentVoltageRatingRequirement, base: str, evidence_matches: bool
) -> tuple[ElectricalCheck, ...]:
    envelope = requirement.rc_charge
    if envelope is None:
        return ()
    if not evidence_matches:
        unavailable = tuple(
            ElectricalCheck(
                id=f"{base}/{name}",
                status="NOT_APPLICABLE",
                detail="RC charging was not compared because native identity, pins or mapped path differ.",
            )
            for name in ("rc-charge-inrush", "rc-charge-time")
        )
        reverse = charge_reverse_current_check(envelope, base, False)
        return unavailable + ((reverse,) if reverse is not None else ())
    current = (
        exact_measure(envelope.maximum_source_voltage_v)
        - exact_measure(envelope.minimum_initial_voltage_v)
    ) / exact_measure(envelope.minimum_series_resistance_ohm)
    # A constant parallel load reduces the asymptotic capacitor voltage.
    source, initial, target, resistance, cap = (
        exact_measure(value)
        for value in (
            envelope.minimum_source_voltage_v,
            envelope.minimum_initial_voltage_v,
            envelope.target_voltage_v,
            envelope.maximum_series_resistance_ohm,
            envelope.maximum_capacitance_f,
        )
    )
    load = exact_measure(envelope.maximum_parallel_load_a or 0)
    final = source - resistance * load
    duration = (
        rc_ratio_logarithm((final - initial) / (final - target), resistance * cap)
        if final > target
        else None
    )
    time_pass = duration is not None and duration <= exact_measure(envelope.allowable_charge_time_s)
    checks: list[ElectricalCheck] = []
    reverse = charge_reverse_current_check(envelope, base, evidence_matches)
    if reverse is not None:
        checks.append(reverse)
    for name, value, passed, unit, basis in (
        (
            "rc-charge-inrush",
            current,
            current <= exact_measure(envelope.allowable_initial_current_a),
            "A",
            envelope.current_basis,
        ),
        ("rc-charge-time", duration, time_pass, "s", envelope.time_basis),
    ):
        try:
            display = float(value) if value is not None else float("inf")
        except OverflowError:
            display = float("inf")
        checks.append(
            ElectricalCheck(
                id=f"{base}/{name}",
                status="PASS" if passed else "FAIL",
                detail=(
                    f"Declared ideal RC charge bound: {name}. Source: {envelope.source_basis}. "
                    f"Resistance: {envelope.resistance_basis}. Capacitance: {envelope.capacitance_basis}. "
                    f"Target: {envelope.target_basis}. Limit: {basis}."
                    + (
                        f" Parallel load: {envelope.parallel_load_basis}."
                        if envelope.parallel_load_basis is not None
                        else ""
                    )
                    + (" Target is unreachable in finite time." if value is None else "")
                ),
                observed=display if isfinite(display) else None,
                unit=unit,
            )
        )
    return tuple(checks)
