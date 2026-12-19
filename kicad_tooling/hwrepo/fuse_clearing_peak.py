"""Check reviewed piecewise fuse peak let-through bounds."""

from .closed_interval_coverage import first_interval_gap
from .electrical_report_models import ElectricalCheck
from .fuse_clearing_models import FuseClearingCoordination


def clearing_peak_checks(
    clearing: FuseClearingCoordination, base: str, applicable: bool
) -> tuple[ElectricalCheck, ...]:
    peak = clearing.peak
    if peak is None or not peak.intervals:
        return ()
    ids = (f"{base}/fuse-clearing-peak-coverage", f"{base}/fuse-clearing-peak-bound")
    if not applicable:
        return tuple(
            ElectricalCheck(id=id_, status="NOT_APPLICABLE", detail="Fuse scope differs.")
            for id_ in ids
        )
    lower, upper = clearing.minimum_fault_current_a, clearing.maximum_fault_current_a
    intervals = tuple(
        i for i in peak.intervals if i.maximum_current_a >= lower and i.minimum_current_a <= upper
    )
    gap = first_interval_gap(
        lower, upper, ((i.minimum_current_a, i.maximum_current_a) for i in intervals)
    )
    maximum = max((i.maximum_peak_current_a for i in intervals), default=None)
    return (
        ElectricalCheck(
            id=ids[0],
            status="FAIL" if gap is not None else "PASS",
            detail=f"Uncovered fault-current interval {gap} A."
            if gap is not None
            else "Peak bounds cover the declared fault range.",
        ),
        ElectricalCheck(
            id=ids[1],
            status="NOT_APPLICABLE"
            if gap is not None or maximum is None
            else "PASS"
            if maximum <= peak.maximum_peak_current_a
            else "FAIL",
            detail=f"Applicable peak bound {maximum} A versus declared {peak.maximum_peak_current_a:g} A.",
            observed=maximum if gap is None else None,
            unit="A" if gap is None and maximum is not None else None,
        ),
    )
