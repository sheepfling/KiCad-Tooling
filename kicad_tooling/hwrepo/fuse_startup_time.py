"""Screen startup duration against reviewed minimum pre-arcing times."""

from .closed_interval_coverage import first_interval_gap
from .electrical_report_models import ElectricalCheck
from .fuse_startup_models import FuseStartupPulse


def startup_time_checks(
    pulse: FuseStartupPulse, base: str, applicable: bool
) -> tuple[ElectricalCheck, ...]:
    curve = pulse.time_curve
    if curve is None:
        return ()
    ids = (f"{base}/fuse-startup-time-coverage", f"{base}/fuse-startup-time-margin")
    if not applicable:
        return tuple(
            ElectricalCheck(id=id_, status="NOT_APPLICABLE", detail="Native fuse identity differs.")
            for id_ in ids
        )
    if pulse.current_envelope is not None and (
        curve.maximum_current_a < pulse.current_envelope.maximum_current_a
        or pulse.maximum_pulse_duration_s < pulse.current_envelope.maximum_duration_s
    ):
        return (
            ElectricalCheck(
                id=ids[0],
                status="FAIL",
                detail="Time curve or pulse duration does not cover the declared startup envelope.",
            ),
            ElectricalCheck(
                id=ids[1], status="NOT_APPLICABLE", detail="A covered startup envelope is required."
            ),
        )
    maximum = curve.maximum_current_a
    intervals = tuple(i for i in curve.intervals if i.minimum_current_a <= maximum)
    gap = first_interval_gap(
        0, maximum, ((i.minimum_current_a, i.maximum_current_a) for i in intervals)
    )
    minimum_time = min((i.minimum_pre_arcing_time_s for i in intervals), default=None)
    return (
        ElectricalCheck(
            id=ids[0],
            status="FAIL" if gap is not None else "PASS",
            detail=f"Startup current coverage has a gap at {gap[0]:g}–{gap[1]:g} A."
            if gap is not None
            else f"Reviewed time intervals cover 0–{maximum:g} A. Basis: {curve.current_basis}.",
        ),
        ElectricalCheck(
            id=ids[1],
            status="NOT_APPLICABLE"
            if gap is not None or minimum_time is None
            else "PASS"
            if pulse.maximum_pulse_duration_s < minimum_time
            else "FAIL",
            detail=(
                f"Startup duration {pulse.maximum_pulse_duration_s:g} s must be below "
                f"minimum pre-arcing time {minimum_time:g} s. Conditions: {curve.matching_conditions_basis}."
            ),
            observed=minimum_time if gap is None else None,
            unit="s" if gap is None else None,
        ),
    )
