"""Compare total clearing I²t with a reviewed withstand bound."""

from .component_rating_models import ComponentPowerRatingRequirement
from .electrical_report_models import ElectricalCheck
from .fuse_clearing_curve import clearing_curve_checks
from .fuse_clearing_peak import clearing_peak_checks
from .fuse_conductor_withstand import conductor_withstand_check
from .fuse_dc_fault_current import dc_fault_range_covers_source
from .fuse_rating_scope import fuse_interrupting_scope_matches


def fuse_clearing_checks(
    requirement: ComponentPowerRatingRequirement, base: str, evidence_matches: bool
) -> tuple[ElectricalCheck, ...]:
    rating = requirement.fuse_interrupting
    coordination = rating.clearing if rating is not None else None
    if rating is None or coordination is None:
        return ()
    names = ("fuse-clearing-scope", "fuse-clearing-withstand")
    if not evidence_matches:
        if coordination.conductor_withstand is not None:
            names += ("fuse-conductor-withstand",)
        unavailable = tuple(
            ElectricalCheck(
                id=f"{base}/{name}",
                status="NOT_APPLICABLE",
                detail="Fuse coordination was not compared because native identity or pins differ.",
            )
            for name in names
        )
        return (
            *unavailable,
            *clearing_curve_checks(coordination, base, False, False),
            *clearing_peak_checks(coordination, base, False),
        )
    scope = (
        fuse_interrupting_scope_matches(rating)
        and dc_fault_range_covers_source(
            rating, coordination.minimum_fault_current_a, coordination.maximum_fault_current_a
        )
        and coordination.clearing_bound_minimum_current_a <= coordination.minimum_fault_current_a
        and coordination.maximum_fault_current_a <= coordination.clearing_bound_maximum_current_a
        and coordination.maximum_fault_current_a <= rating.rated_interrupting_current_a
        and coordination.maximum_fault_current_a <= rating.prospective_fault_current_a
    )
    checks = (
        ElectricalCheck(
            id=f"{base}/{names[0]}",
            status="PASS" if scope else "FAIL",
            detail=(
                f"Fault range {coordination.minimum_fault_current_a:g}–"
                f"{coordination.maximum_fault_current_a:g} A versus clearing-bound range "
                f"{coordination.clearing_bound_minimum_current_a:g}–"
                f"{coordination.clearing_bound_maximum_current_a:g} A. "
                f"Fault basis: {coordination.fault_basis}. Rating: {rating.rating_basis}. "
                f"Clearing basis: {coordination.clearing_basis}. "
                "The range must also fit the reviewed interrupting scope."
            ),
        ),
        ElectricalCheck(
            id=f"{base}/{names[1]}",
            status=(
                "PASS"
                if coordination.maximum_total_clearing_a2s <= coordination.minimum_withstand_a2s
                else "FAIL"
            )
            if scope
            else "NOT_APPLICABLE",
            detail=(
                f"Total clearing {coordination.maximum_total_clearing_a2s:g} A²s versus "
                f"withstand {coordination.minimum_withstand_a2s:g} A²s. "
                f"Clearing: {coordination.clearing_basis}. Withstand: {coordination.withstand_basis}."
            )
            if scope
            else "The fault range is outside the reviewed clearing or interrupting scope.",
            observed=coordination.maximum_total_clearing_a2s if scope else None,
            unit="A²s" if scope else None,
        ),
    )
    conductor = conductor_withstand_check(coordination, f"{base}/fuse-conductor-withstand")
    if conductor is not None:
        checks = (*checks, conductor)
    return (
        *checks,
        *clearing_curve_checks(coordination, base, True, scope),
        *clearing_peak_checks(coordination, base, scope),
    )
