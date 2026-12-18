"""Bound initial current and time to target for an ideal RC charge."""

from decimal import Decimal, localcontext
from math import isfinite

from .capacitor_rc_charge_reverse import charge_reverse_current_check
from .component_rating_models import ComponentVoltageRatingRequirement
from .electrical_report_models import ElectricalCheck
from .rating_utilization import exact_measure
from .rc_log_precision import rc_calculation_context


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
    # For a fixed target, the slowest charge uses the lowest source voltage.
    # Initial voltage is the minimum reviewed value for both bounds.
    source, initial, target, resistance, cap = (
        Decimal(str(value))
        for value in (
            envelope.minimum_source_voltage_v,
            envelope.minimum_initial_voltage_v,
            envelope.target_voltage_v,
            envelope.maximum_series_resistance_ohm,
            envelope.maximum_capacitance_f,
        )
    )
    # Preserve a small target step relative to a large source voltage when
    # forming the logarithm. Float inputs can span hundreds of decades.
    with localcontext(rc_calculation_context(source, initial, target)):
        duration = resistance * cap * ((source - initial) / (source - target)).ln()
        time_pass = duration <= Decimal(str(envelope.allowable_charge_time_s))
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
            display = float(value)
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
                ),
                observed=display if isfinite(display) else None,
                unit=unit,
            )
        )
    return tuple(checks)
