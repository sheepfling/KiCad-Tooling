"""Check fuse interrupting capacity only within the reviewed rating scope."""

from .component_rating_models import ComponentPowerRatingRequirement
from .electrical_report_models import ElectricalCheck
from .fuse_dc_fault_current import dc_fault_current_check
from .fuse_dc_time_constant import dc_time_constant_calculation
from .fuse_rating_scope import fuse_interrupting_scope_matches


def fuse_interrupting_checks(
    requirement: ComponentPowerRatingRequirement, base: str, evidence_matches: bool
) -> tuple[ElectricalCheck, ...]:
    rating = requirement.fuse_interrupting
    if rating is None:
        return ()
    names: tuple[str, ...] = ("fuse-circuit-scope", "fuse-interrupting-current")
    if not evidence_matches:
        if rating.dc_fault_current_basis is not None:
            names += ("fuse-dc-fault-current-bound",)
        if rating.dc_time_constant is not None:
            names += ("fuse-dc-time-constant",)
            if rating.dc_time_constant.circuit_parameters is not None:
                names += ("fuse-dc-time-constant-calculation",)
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
    current_scope = fuse_interrupting_scope_matches(rating)
    checks = (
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
            if current_scope
            else "NOT_APPLICABLE",
            detail=(
                f"Prospective fault {rating.prospective_fault_current_a:g} A versus "
                f"interrupting rating {rating.rated_interrupting_current_a:g} A. "
                f"Fault basis: {rating.fault_basis}. Rating: {rating.rating_basis}."
            )
            if current_scope
            else "Interrupting rating does not cover the declared circuit scope.",
            observed=rating.prospective_fault_current_a if current_scope else None,
            unit="A" if current_scope else None,
        ),
    )
    fault_bound = dc_fault_current_check(rating, check_id=f"{base}/fuse-dc-fault-current-bound")
    if fault_bound is not None:
        checks += (fault_bound,)
    time_constant = rating.dc_time_constant
    if time_constant is None:
        return checks
    calculation = dc_time_constant_calculation(
        time_constant, check_id=f"{base}/fuse-dc-time-constant-calculation"
    )
    return (
        checks
        + ((calculation,) if calculation is not None else ())
        + (
            ElectricalCheck(
                id=f"{base}/fuse-dc-time-constant",
                status=(
                    "PASS"
                    if time_constant.maximum_circuit_time_constant_s
                    <= time_constant.rated_maximum_time_constant_s
                    else "FAIL"
                )
                if scope
                else "NOT_APPLICABLE",
                detail=(
                    f"DC circuit time constant {time_constant.maximum_circuit_time_constant_s:g} s "
                    f"against reviewed rating scope {time_constant.rated_maximum_time_constant_s:g} s. "
                    f"Basis: {time_constant.basis}."
                    if scope
                    else "DC interrupting voltage scope is not satisfied."
                ),
                observed=time_constant.maximum_circuit_time_constant_s if scope else None,
                unit="s" if scope else None,
            ),
        )
    )
