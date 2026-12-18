"""Bound ideal forward RC charge delivered by the voltage source."""

from .capacitor_rc_charge_models import CapacitorRcCharge
from .capacitor_rc_returned_source import charge_returned_source_checks
from .electrical_report_models import ElectricalCheck
from .rating_utilization import exact_measure, finite_fraction_display


def charge_source_limit_checks(
    charge: CapacitorRcCharge, base: str, evidence_matches: bool
) -> tuple[ElectricalCheck, ...]:
    limits = charge.source_limits
    if limits is None:
        return ()
    source = exact_measure(charge.maximum_source_voltage_v)
    delta = source - exact_measure(charge.minimum_initial_voltage_v)
    capacitance = exact_measure(charge.maximum_capacitance_f)
    values = (
        (
            "charge",
            capacitance * delta,
            limits.maximum_delivered_charge_c,
            "C",
            limits.charge_basis,
        ),
        (
            "energy",
            source * capacitance * delta,
            limits.maximum_delivered_energy_j,
            "J",
            limits.energy_basis,
        ),
        (
            "power",
            source * delta / exact_measure(charge.minimum_series_resistance_ohm),
            limits.maximum_peak_power_w,
            "W",
            limits.power_basis,
        ),
    )
    checks: list[ElectricalCheck] = []
    for name, value, limit, unit, basis in values:
        if limit is None:
            continue
        checks.append(
            ElectricalCheck(
                id=f"{base}/rc-source-delivery-{name}",
                status=("PASS" if value <= exact_measure(limit) else "FAIL")
                if evidence_matches
                else "NOT_APPLICABLE",
                detail=(
                    f"Ideal forward source {name} must fit {limit:g} {unit}. "
                    f"Limit basis: {basis}. Source: {charge.source_basis}. "
                    f"Capacitance: {charge.capacitance_basis}. Resistance: {charge.resistance_basis}."
                )
                if evidence_matches
                else "Native charge path evidence differs.",
                observed=finite_fraction_display(value) if evidence_matches else None,
                unit=unit if evidence_matches else None,
            )
        )
    return tuple(checks) + charge_returned_source_checks(charge, base, evidence_matches)
