"""Compare reviewed fuse energy bounds on overlapping current intervals."""

from .closed_interval_coverage import first_interval_gap
from .electrical_report_models import ElectricalCheck
from .fuse_selectivity_models import FuseSelectivity


def selectivity_curve_checks(
    spec: FuseSelectivity, base: str, applicable: bool
) -> tuple[ElectricalCheck, ...]:
    """Require both curves to cover the fault range before comparing their bounds."""
    if not spec.downstream_intervals or not spec.upstream_intervals:
        return ()
    ids = (
        f"{base}/fuse-selectivity-curve-coverage",
        f"{base}/fuse-selectivity-curve-energy",
        f"{base}/fuse-selectivity-curve-consistency",
    )
    if not applicable:
        return tuple(
            ElectricalCheck(id=id_, status="NOT_APPLICABLE", detail="Fuse path or scope differs.")
            for id_ in ids
        )
    lower, upper = spec.minimum_fault_current_a, spec.maximum_fault_current_a
    downstream = spec.downstream_intervals
    upstream = spec.upstream_intervals
    gaps = tuple(
        (name, gap)
        for name, intervals in (("downstream", downstream), ("upstream", upstream))
        if (
            gap := first_interval_gap(
                lower, upper, ((i.minimum_current_a, i.maximum_current_a) for i in intervals)
            )
        )
        is not None
    )
    overlaps = [
        (d.maximum_total_clearing_a2s, u.minimum_pre_arcing_a2s)
        for d in downstream
        for u in upstream
        if max(lower, d.minimum_current_a, u.minimum_current_a)
        <= min(upper, d.maximum_current_a, u.maximum_current_a)
    ]
    violations = sum(d >= u for d, u in overlaps)
    contradictions = tuple(
        sorted(
            [
                f"downstream {item.minimum_current_a:g}–{item.maximum_current_a:g} A: "
                f"{item.maximum_total_clearing_a2s:g} > {spec.maximum_downstream_total_a2s:g} A²s"
                for item in downstream
                if item.maximum_current_a >= lower
                and item.minimum_current_a <= upper
                and item.maximum_total_clearing_a2s > spec.maximum_downstream_total_a2s
            ]
            + [
                f"upstream {item.minimum_current_a:g}–{item.maximum_current_a:g} A: "
                f"{item.minimum_pre_arcing_a2s:g} < {spec.minimum_upstream_pre_arcing_a2s:g} A²s"
                for item in upstream
                if item.maximum_current_a >= lower
                and item.minimum_current_a <= upper
                and item.minimum_pre_arcing_a2s < spec.minimum_upstream_pre_arcing_a2s
            ]
        )
    )
    consistency = ElectricalCheck(
        id=ids[2],
        status="NOT_APPLICABLE" if gaps else "FAIL" if contradictions else "PASS",
        detail=(
            "Complete interval coverage is required."
            if gaps
            else "; ".join(contradictions)
            if contradictions
            else "Applicable intervals agree with the declared aggregate energy bounds."
        ),
    )
    return (
        ElectricalCheck(
            id=ids[0],
            status="FAIL" if gaps else "PASS",
            detail=(
                "; ".join(f"{name} gap {a:g}–{b:g} A" for name, (a, b) in gaps)
                if gaps
                else "Both reviewed curves cover the full fault range."
            ),
        ),
        ElectricalCheck(
            id=ids[1],
            status="NOT_APPLICABLE" if gaps else "FAIL" if violations else "PASS",
            detail=(
                "Complete coverage of both curves is required."
                if gaps
                else f"{violations} overlapping interval pairs violate strict energy separation."
            ),
        ),
        consistency,
    )
