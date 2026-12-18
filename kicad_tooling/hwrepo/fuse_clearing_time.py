"""Compare reviewed total clearing time with circuit fault withstand time."""

from .component_rating_models import ComponentPowerRatingRequirement
from .electrical_report_models import ElectricalCheck
from .fuse_clearing_time_curve import clearing_time_curve_checks
from .fuse_dc_fault_current import dc_fault_range_covers_source
from .fuse_rating_scope import fuse_interrupting_scope_matches


def fuse_clearing_time_checks(
    requirement: ComponentPowerRatingRequirement, base: str, evidence_matches: bool
) -> tuple[ElectricalCheck, ...]:
    rating = requirement.fuse_interrupting
    timing = rating.clearing_time if rating is not None else None
    if rating is None or timing is None:
        return ()
    names = ("fuse-clearing-time-scope", "fuse-clearing-time")
    if not evidence_matches:
        return tuple(
            ElectricalCheck(
                id=f"{base}/{name}",
                status="NOT_APPLICABLE",
                detail="Clearing time was not compared because native identity or pins differ.",
            )
            for name in names
        ) + clearing_time_curve_checks(timing, base, False)
    scope = (
        fuse_interrupting_scope_matches(rating)
        and dc_fault_range_covers_source(
            rating, timing.minimum_fault_current_a, timing.maximum_fault_current_a
        )
        and timing.curve_minimum_current_a <= timing.minimum_fault_current_a
        and timing.maximum_fault_current_a <= timing.curve_maximum_current_a
        and timing.maximum_fault_current_a <= rating.rated_interrupting_current_a
        and timing.maximum_fault_current_a <= rating.prospective_fault_current_a
    )
    return (
        ElectricalCheck(
            id=f"{base}/{names[0]}",
            status="PASS" if scope else "FAIL",
            detail=(
                f"Fault range {timing.minimum_fault_current_a:g}–{timing.maximum_fault_current_a:g} A "
                f"versus curve range {timing.curve_minimum_current_a:g}–{timing.curve_maximum_current_a:g} A. "
                f"Interrupting scope must cover the circuit. Fault basis: {timing.fault_basis}. "
                f"Curve: {timing.curve_basis}."
            ),
        ),
        ElectricalCheck(
            id=f"{base}/{names[1]}",
            status=(
                "PASS"
                if timing.maximum_total_clearing_time_s <= timing.allowable_fault_duration_s
                else "FAIL"
            )
            if scope
            else "NOT_APPLICABLE",
            detail=(
                f"Total clearing {timing.maximum_total_clearing_time_s:g} s versus allowable "
                f"{timing.allowable_fault_duration_s:g} s. Withstand: {timing.withstand_basis}."
            )
            if scope
            else "Fault range is outside the reviewed clearing or interrupting scope.",
            observed=timing.maximum_total_clearing_time_s if scope else None,
            unit="s" if scope else None,
        ),
    ) + clearing_time_curve_checks(timing, base, scope)
