"""Reviewed rectangular transient limits for one connector contact."""

from .electrical_report_models import ElectricalCheck
from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel
from .rating_utilization import exact_measure, finite_fraction_display


class ConnectorContactPulseLimit(StrictModel):
    """Source-reviewed single-pulse bounds for the installed contact."""

    maximum_pulse_current_a: ElectricalPositive
    maximum_pulse_duration_s: ElectricalPositive
    allowable_pulse_current_a: ElectricalPositive
    rated_pulse_duration_s: ElectricalPositive
    allowable_i2t_a2s: ElectricalPositive
    basis: NonEmptyText


def connector_contact_pulse_checks(
    limit: ConnectorContactPulseLimit, check_id: str, pin: str, *, applicable: bool
) -> tuple[ElectricalCheck, ...]:
    """Compare peak, duration and rectangular I²t only for a verified contact."""
    if not applicable:
        return tuple(
            ElectricalCheck(
                id=f"{check_id}/{kind}",
                status="NOT_APPLICABLE",
                detail="Pulse limits require verified contact identity and assignment.",
            )
            for kind in ("duration", "current", "i2t")
        )
    duration_ok = limit.maximum_pulse_duration_s <= limit.rated_pulse_duration_s
    duration = ElectricalCheck(
        id=f"{check_id}/duration",
        status="PASS" if duration_ok else "FAIL",
        detail=f"{pin}: pulse duration compared with reviewed rating. Basis: {limit.basis}.",
    )
    if not duration_ok:
        return (duration,) + tuple(
            ElectricalCheck(
                id=f"{check_id}/{kind}",
                status="NOT_APPLICABLE",
                detail="Pulse duration exceeds the reviewed rating duration.",
            )
            for kind in ("current", "i2t")
        )
    peak = exact_measure(limit.maximum_pulse_current_a)
    i2t = peak * peak * exact_measure(limit.maximum_pulse_duration_s)
    results = [duration]
    for kind, value, allowance, unit in (
        ("current", peak, limit.allowable_pulse_current_a, "A"),
        ("i2t", i2t, limit.allowable_i2t_a2s, "A²s"),
    ):
        display = finite_fraction_display(value)
        results.append(
            ElectricalCheck(
                id=f"{check_id}/{kind}",
                status="PASS" if value <= exact_measure(allowance) else "FAIL",
                detail=(
                    f"{pin}: rectangular pulse {kind} {display if display is not None else 'above report range'} "
                    f"{unit} against {allowance:g} {unit}. Basis: {limit.basis}."
                ),
                observed=display,
                unit=unit,
            )
        )
    return tuple(results)
