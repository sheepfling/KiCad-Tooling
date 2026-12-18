"""Bound ideal charge and energy returned to a precharged capacitor's source."""

from .capacitor_rc_charge_models import CapacitorRcCharge
from .electrical_report_models import ElectricalCheck
from .rating_utilization import exact_measure, finite_fraction_display


def charge_returned_source_checks(
    charge: CapacitorRcCharge, base: str, evidence_matches: bool
) -> tuple[ElectricalCheck, ...]:
    limits = charge.source_limits
    if limits is None or charge.maximum_initial_voltage_v is None:
        return ()
    initial = exact_measure(charge.maximum_initial_voltage_v)
    minimum_source = exact_measure(charge.minimum_source_voltage_v)
    maximum_source = exact_measure(charge.maximum_source_voltage_v)
    delta = max(0, initial - minimum_source)
    # Returned energy and source power peak at Vsource = Vinitial / 2
    # when that voltage lies within the reviewed source interval.
    source = min(max(initial / 2, minimum_source), maximum_source)
    source_product = max(0, source * (initial - source))
    capacitance = exact_measure(charge.maximum_capacitance_f)
    values = (
        (
            "charge",
            capacitance * delta,
            limits.maximum_returned_charge_c,
            "C",
            limits.returned_charge_basis,
        ),
        (
            "energy",
            capacitance * source_product,
            limits.maximum_returned_energy_j,
            "J",
            limits.returned_energy_basis,
        ),
        (
            "power",
            source_product / exact_measure(charge.minimum_series_resistance_ohm),
            limits.maximum_returned_peak_power_w,
            "W",
            limits.returned_power_basis,
        ),
    )
    return tuple(
        ElectricalCheck(
            id=f"{base}/rc-source-returned-{name}",
            status=("PASS" if value <= exact_measure(limit) else "FAIL")
            if evidence_matches
            else "NOT_APPLICABLE",
            detail=(
                f"Ideal returned source {name} must fit {limit:g} {unit}. Limit basis: {basis}. "
                f"Initial voltage: {charge.initial_voltage_basis}. Source: {charge.source_basis}."
            )
            if evidence_matches
            else "Native charge path evidence differs.",
            observed=finite_fraction_display(value) if evidence_matches else None,
            unit=unit if evidence_matches else None,
        )
        for name, value, limit, unit, basis in values
        if limit is not None
    )
