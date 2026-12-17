"""Check fuse interrupting capacity only within the reviewed rating scope."""

from .component_rating_models import ComponentPowerRatingRequirement
from .electrical_report_models import ElectricalCheck


def fuse_interrupting_checks(
    requirement: ComponentPowerRatingRequirement, base: str, evidence_matches: bool
) -> tuple[ElectricalCheck, ...]:
    rating = requirement.fuse_interrupting
    if rating is None:
        return ()
    names = ("fuse-circuit-scope", "fuse-interrupting-current")
    if not evidence_matches:
        return tuple(
            ElectricalCheck(
                id=f"{base}/{name}",
                status="NOT_APPLICABLE",
                detail="Fuse rating was not compared because native identity or pins differ.",
            )
            for name in names
        )
    scope = (
        rating.circuit_kind == rating.rated_circuit_kind
        and rating.maximum_circuit_voltage_v <= rating.rated_interrupting_voltage_v
    )
    return (
        ElectricalCheck(
            id=f"{base}/{names[0]}",
            status="PASS" if scope else "FAIL",
            detail=(
                f"Circuit {rating.circuit_kind} {rating.maximum_circuit_voltage_v:g} V versus "
                f"rating {rating.rated_circuit_kind} {rating.rated_interrupting_voltage_v:g} V. "
                f"Conditions: {rating.conditions_basis}. Rating: {rating.rating_basis}."
            ),
        ),
        ElectricalCheck(
            id=f"{base}/{names[1]}",
            status=(
                "PASS"
                if rating.prospective_fault_current_a <= rating.rated_interrupting_current_a
                else "FAIL"
            )
            if scope
            else "NOT_APPLICABLE",
            detail=(
                f"Prospective fault {rating.prospective_fault_current_a:g} A versus "
                f"interrupting rating {rating.rated_interrupting_current_a:g} A. "
                f"Fault basis: {rating.fault_basis}. Rating: {rating.rating_basis}."
            )
            if scope
            else "Interrupting rating does not cover the declared circuit scope.",
            observed=rating.prospective_fault_current_a if scope else None,
            unit="A" if scope else None,
        ),
    )
