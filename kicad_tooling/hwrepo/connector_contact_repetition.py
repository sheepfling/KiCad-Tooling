"""Reviewed periodic contact-current heating bounds."""

from .connector_contact_pulse import ConnectorContactPulseLimit
from .electrical_report_models import ElectricalCheck
from .model_primitives import ElectricalPositive, NonEmptyText, NonNegativeMeasure, StrictModel
from .rating_utilization import exact_measure, finite_fraction_display


class ConnectorContactRepetitionLimit(StrictModel):
    """A reviewed rectangular pulse train with bounded between-pulse current."""

    minimum_period_s: ElectricalPositive
    rated_minimum_period_s: ElectricalPositive
    maximum_idle_current_a: NonNegativeMeasure
    allowable_rms_current_a: ElectricalPositive
    basis: NonEmptyText


def connector_contact_repetition_checks(
    pulse: ConnectorContactPulseLimit,
    limit: ConnectorContactRepetitionLimit,
    check_id: str,
    pin: str,
    *,
    applicable: bool,
) -> tuple[ElectricalCheck, ...]:
    """Compare repetition and mean-square current against reviewed limits."""
    if not applicable:
        return tuple(
            ElectricalCheck(
                id=f"{check_id}/{kind}",
                status="NOT_APPLICABLE",
                detail="Repetition requires verified contact identity and assignment.",
            )
            for kind in ("period", "rms")
        )
    duration = exact_measure(pulse.maximum_pulse_duration_s)
    period = exact_measure(limit.minimum_period_s)
    period_ok = (
        period >= exact_measure(limit.rated_minimum_period_s)
        and duration <= period
        and pulse.rated_pulse_duration_s <= limit.rated_minimum_period_s
    )
    period_check = ElectricalCheck(
        id=f"{check_id}/period",
        status="PASS" if period_ok else "FAIL",
        detail=f"{pin}: operating period {limit.minimum_period_s:g} s and pulse duration "
        f"{pulse.maximum_pulse_duration_s:g} s against reviewed period "
        f"{limit.rated_minimum_period_s:g} s. Basis: {limit.basis}.",
    )
    if not period_ok or pulse.maximum_pulse_duration_s > pulse.rated_pulse_duration_s:
        return (
            period_check,
            ElectricalCheck(
                id=f"{check_id}/rms",
                status="NOT_APPLICABLE",
                detail="Pulse duration or repetition period is outside reviewed limits.",
            ),
        )
    peak = exact_measure(pulse.maximum_pulse_current_a)
    idle = exact_measure(limit.maximum_idle_current_a)
    # With an upper duration and lower period, maximum duty is
    # duration / minimum period. If idle current is larger, bound by idle alone.
    mean_square = max(
        idle * idle,
        (peak * peak * duration + idle * idle * (period - duration)) / period,
    )
    allowance = exact_measure(limit.allowable_rms_current_a) ** 2
    display = finite_fraction_display(mean_square)
    return (
        period_check,
        ElectricalCheck(
            id=f"{check_id}/rms",
            status="PASS" if mean_square <= allowance else "FAIL",
            detail=f"{pin}: rectangular mean-square current "
            f"{display if display is not None else 'above report range'} A² against "
            f"{limit.allowable_rms_current_a:g} A RMS allowance. Basis: {limit.basis}.",
            observed=display,
            unit="A²",
        ),
    )
