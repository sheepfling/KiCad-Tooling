"""Check coverage of reviewed piecewise total-clearing energy bounds."""

from .electrical_report_models import ElectricalCheck
from .fuse_clearing_models import FuseClearingCoordination


def clearing_curve_checks(
    coordination: FuseClearingCoordination, base: str, evidence_matches: bool, scope: bool
) -> tuple[ElectricalCheck, ...]:
    """Require continuous interval coverage before comparing the energy bound."""
    if not coordination.curve_intervals:
        return ()
    ids = (f"{base}/fuse-clearing-curve-coverage", f"{base}/fuse-clearing-curve-bound")
    if not evidence_matches:
        return tuple(
            ElectricalCheck(id=id_, status="NOT_APPLICABLE", detail="Native fuse identity differs.")
            for id_ in ids
        )
    lower, upper = coordination.minimum_fault_current_a, coordination.maximum_fault_current_a
    intervals = sorted(
        (
            item
            for item in coordination.curve_intervals
            if item.maximum_current_a >= lower and item.minimum_current_a <= upper
        ),
        key=lambda item: (item.minimum_current_a, item.maximum_current_a),
    )
    covered_to = lower
    gap: str | None = None
    for interval in intervals:
        if interval.minimum_current_a > covered_to:
            gap = f"{covered_to:g}–{interval.minimum_current_a:g} A"
            break
        covered_to = max(covered_to, interval.maximum_current_a)
    if not intervals or covered_to < upper:
        gap = gap or f"{covered_to:g}–{upper:g} A"
    covered = gap is None
    maximum = max((item.maximum_total_clearing_a2s for item in intervals), default=None)
    usable = covered and scope
    return (
        ElectricalCheck(
            id=ids[0],
            status="PASS" if covered else "FAIL",
            detail=(
                "Reviewed intervals cover the full fault range."
                if covered
                else f"Reviewed clearing intervals leave a gap at {gap}."
            ),
        ),
        ElectricalCheck(
            id=ids[1],
            status=(
                "PASS"
                if maximum is not None and maximum <= coordination.maximum_total_clearing_a2s
                else "FAIL"
            )
            if usable
            else "NOT_APPLICABLE",
            detail=(
                f"Largest applicable interval bound {maximum:g} A²s versus declared "
                f"{coordination.maximum_total_clearing_a2s:g} A²s."
                if usable and maximum is not None
                else "Complete interval and interrupting scope are required."
            ),
            observed=maximum if usable else None,
            unit="A²s" if usable else None,
        ),
    )
