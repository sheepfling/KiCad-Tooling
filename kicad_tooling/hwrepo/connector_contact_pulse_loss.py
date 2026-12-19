"""Reviewed resistive loss bounds during a rectangular contact pulse."""

from .electrical_report_models import ElectricalCheck
from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel
from .rating_utilization import exact_measure, finite_fraction_display


class ConnectorPulseLossLimit(StrictModel):
    """Contact resistance and transient allowances under reviewed conditions."""

    maximum_resistance_ohms: ElectricalPositive
    maximum_drop_v: ElectricalPositive
    maximum_energy_j: ElectricalPositive
    basis: NonEmptyText


def connector_pulse_loss_checks(
    limit: ConnectorPulseLossLimit,
    current_a: float,
    duration_s: float,
    check_id: str,
    pin: str,
    *,
    applicable: bool,
) -> tuple[ElectricalCheck, ...]:
    """Bound I R and I² R t using the reviewed pulse and resistance."""
    if not applicable:
        return tuple(
            ElectricalCheck(
                id=f"{check_id}/{kind}",
                status="NOT_APPLICABLE",
                detail="Pulse loss requires verified contact and valid pulse duration.",
            )
            for kind in ("drop", "energy")
        )
    current, duration = exact_measure(current_a), exact_measure(duration_s)
    resistance = exact_measure(limit.maximum_resistance_ohms)
    results: list[ElectricalCheck] = []
    for kind, value, allowance, unit in (
        ("drop", current * resistance, limit.maximum_drop_v, "V"),
        ("energy", current * current * resistance * duration, limit.maximum_energy_j, "J"),
    ):
        display = finite_fraction_display(value)
        results.append(
            ElectricalCheck(
                id=f"{check_id}/{kind}",
                status="PASS" if value <= exact_measure(allowance) else "FAIL",
                detail=f"{pin}: pulse {kind} {display if display is not None else 'above report range'} "
                f"{unit} against {allowance:g} {unit}. Basis: {limit.basis}.",
                observed=display,
                unit=unit,
            )
        )
    return tuple(results)
