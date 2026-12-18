"""Check reviewed piecewise total-clearing time bounds."""

from .closed_interval_coverage import first_interval_gap
from .electrical_report_models import ElectricalCheck
from .fuse_clearing_time_models import FuseClearingTime


def clearing_time_curve_checks(
    timing: FuseClearingTime, base: str, applicable: bool
) -> tuple[ElectricalCheck, ...]:
    """Check continuous coverage and the largest applicable time bound."""
    if not timing.curve_intervals:
        return ()
    ids = (f"{base}/fuse-clearing-time-curve-coverage", f"{base}/fuse-clearing-time-curve-bound")
    if not applicable:
        return tuple(
            ElectricalCheck(id=id_, status="NOT_APPLICABLE", detail="Fuse path or scope differs.")
            for id_ in ids
        )
    lower, upper = timing.minimum_fault_current_a, timing.maximum_fault_current_a
    intervals = tuple(
        i
        for i in timing.curve_intervals
        if i.maximum_current_a >= lower and i.minimum_current_a <= upper
    )
    gap = first_interval_gap(
        lower, upper, ((i.minimum_current_a, i.maximum_current_a) for i in intervals)
    )
    maximum = max((i.maximum_total_clearing_time_s for i in intervals), default=None)
    return (
        ElectricalCheck(
            id=ids[0],
            status="FAIL" if gap is not None else "PASS",
            detail=f"Uncovered current span {gap[0]:g}–{gap[1]:g} A."
            if gap is not None
            else "Reviewed time intervals cover the full fault range.",
        ),
        ElectricalCheck(
            id=ids[1],
            status="NOT_APPLICABLE"
            if gap is not None or maximum is None
            else "PASS"
            if maximum <= timing.maximum_total_clearing_time_s
            else "FAIL",
            detail=(
                f"Largest applicable time {maximum:g} s versus declared "
                f"{timing.maximum_total_clearing_time_s:g} s."
                if gap is None and maximum is not None
                else "Complete time coverage is required."
            ),
            observed=maximum if gap is None else None,
            unit="s" if gap is None else None,
        ),
    )
