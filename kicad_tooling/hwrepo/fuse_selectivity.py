"""Screen series-fuse energy selectivity within a reviewed common fault range."""

from .casefold_mapping_lookup import lookup_unique_casefold
from .component_rating_models import ComponentPowerRatingRequirement
from .electrical_report_models import ElectricalCheck
from .fuse_dc_fault_current import dc_fault_range_covers_source
from .fuse_rating_scope import fuse_interrupting_scope_matches
from .fuse_selectivity_clearing import selectivity_clearing_check
from .fuse_selectivity_curves import selectivity_curve_checks
from .fuse_upstream_rating_scope import upstream_time_constant_matches
from .netlist_contract_models import NetlistContract
from .power_path_models import PowerPathEndpointRequirement
from .power_paths import power_path_endpoint_issues


def fuse_selectivity_checks(
    requirement: ComponentPowerRatingRequirement,
    observed: NetlistContract,
    base: str,
    evidence_matches: bool,
) -> tuple[ElectricalCheck, ...]:
    rating = requirement.fuse_interrupting
    selectivity = rating.selectivity if rating is not None else None
    if rating is None or selectivity is None:
        return ()
    names = ("fuse-selectivity-path", "fuse-selectivity-scope", "fuse-selectivity-energy")
    if not evidence_matches:
        return (
            tuple(
                ElectricalCheck(
                    id=f"{base}/{name}",
                    status="NOT_APPLICABLE",
                    detail="Selectivity was not compared because downstream identity or pins differ.",
                )
                for name in names
            )
            + selectivity_curve_checks(selectivity, base, False)
            + _clearing_checks(requirement, base, False)
        )
    issues: list[str] = []
    if selectivity.upstream_reference.casefold() == requirement.reference.casefold():
        issues.append("upstream and downstream fuse references must differ")
    if selectivity.upstream_nets[1] != requirement.nets[0]:
        issues.append("upstream output must meet the downstream input net")
    if selectivity.upstream_nets[0] in requirement.nets:
        issues.append("upstream input must be distinct from downstream nets")
    for pin, net in zip(selectivity.upstream_pins, selectivity.upstream_nets, strict=True):
        endpoint = PowerPathEndpointRequirement(
            reference=selectivity.upstream_reference,
            pin=pin,
            symbol="Device:Fuse",
            footprint=selectivity.upstream_footprint,
            net=net,
        )
        issues.extend(power_path_endpoint_issues(endpoint, observed))
    component = lookup_unique_casefold(observed.components, selectivity.upstream_reference)
    inventory = lookup_unique_casefold(
        observed.component_pin_numbers, selectivity.upstream_reference
    )
    if component is None or component.part_id != selectivity.upstream_part_id:
        issues.append("upstream fuse part ID differs")
    if inventory is None or len(inventory) != 2:
        issues.append("upstream fuse must have exactly two native pins")
    scope = (
        fuse_interrupting_scope_matches(rating)
        and dc_fault_range_covers_source(
            rating, selectivity.minimum_fault_current_a, selectivity.maximum_fault_current_a
        )
        and rating.circuit_kind == selectivity.upstream_rated_circuit_kind
        and upstream_time_constant_matches(rating, selectivity)
        and rating.maximum_circuit_voltage_v <= selectivity.upstream_rated_voltage_v
        and selectivity.maximum_fault_current_a <= selectivity.upstream_interrupting_current_a
        and selectivity.curve_minimum_current_a <= selectivity.minimum_fault_current_a
        and selectivity.maximum_fault_current_a <= selectivity.curve_maximum_current_a
        and selectivity.maximum_fault_current_a <= rating.rated_interrupting_current_a
        and selectivity.maximum_fault_current_a <= rating.prospective_fault_current_a
    )
    return (
        (
            ElectricalCheck(
                id=f"{base}/{names[0]}",
                status="FAIL" if issues else "PASS",
                detail=(
                    f"Series fuse path: {'; '.join(issues)}."
                    if issues
                    else f"Mapped series fuse endpoints match. Path basis: {selectivity.path_basis}."
                ),
            ),
            ElectricalCheck(
                id=f"{base}/{names[1]}",
                status=("PASS" if scope else "FAIL") if not issues else "NOT_APPLICABLE",
                detail=(
                    f"Fault range {selectivity.minimum_fault_current_a:g}–"
                    f"{selectivity.maximum_fault_current_a:g} A; curve range "
                    f"{selectivity.curve_minimum_current_a:g}–{selectivity.curve_maximum_current_a:g} A. "
                    f"Fault basis: {selectivity.fault_basis}. Interrupting and reviewed upstream "
                    f"DC time-constant scope also apply. Basis: {selectivity.upstream_time_constant_basis}."
                )
                if not issues
                else "Series fuse path does not match.",
            ),
            ElectricalCheck(
                id=f"{base}/{names[2]}",
                status=(
                    "PASS"
                    if selectivity.maximum_downstream_total_a2s
                    < selectivity.minimum_upstream_pre_arcing_a2s
                    else "FAIL"
                )
                if not issues and scope
                else "NOT_APPLICABLE",
                detail=(
                    f"Downstream total clearing {selectivity.maximum_downstream_total_a2s:g} A²s "
                    f"must be below upstream pre-arcing {selectivity.minimum_upstream_pre_arcing_a2s:g} A²s. "
                    f"Downstream: {selectivity.downstream_curve_basis}. Upstream: "
                    f"{selectivity.upstream_curve_basis}. Conditions: {selectivity.matching_conditions_basis}."
                )
                if not issues and scope
                else "Path or rating scope does not match.",
            ),
        )
        + selectivity_curve_checks(selectivity, base, not issues and scope)
        + _clearing_checks(requirement, base, not issues and scope)
    )


def _clearing_checks(
    requirement: ComponentPowerRatingRequirement, base: str, applicable: bool
) -> tuple[ElectricalCheck, ...]:
    check = selectivity_clearing_check(requirement, base, applicable)
    return (check,) if check is not None else ()
