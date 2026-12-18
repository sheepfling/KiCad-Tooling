"""Bind optional series-member nominal ranges to native capacitor values."""

from fractions import Fraction

from .capacitance_values import parse_capacitance_pf
from .capacitor_series_models import SeriesCapacitorSharing
from .casefold_mapping_lookup import lookup_unique_casefold
from .component_rating_models import ComponentVoltageRatingRequirement
from .electrical_report_models import ElectricalCheck
from .netlist_contract_models import NetlistContract
from .rating_utilization import exact_measure, finite_fraction_display


def series_nominal_checks(
    group: SeriesCapacitorSharing,
    requirements: dict[str, ComponentVoltageRatingRequirement],
    observed: NetlistContract,
    applicable: bool,
) -> tuple[ElectricalCheck, ...]:
    """Check explicitly reviewed nominal values after native topology matches."""
    checks: list[ElectricalCheck] = []
    for member in group.members:
        if (
            member.minimum_nominal_capacitance_f is None
            or member.maximum_nominal_capacitance_f is None
        ):
            continue
        check_id = f"capacitor-series/{group.id}/{member.requirement_id}/nominal-capacitance"
        if not applicable:
            checks.append(
                ElectricalCheck(
                    id=check_id, status="NOT_APPLICABLE", detail="Native stack differs."
                )
            )
            continue
        requirement = requirements[member.requirement_id.casefold()]
        part = lookup_unique_casefold(observed.components, requirement.reference)
        picofarads = None if part is None else parse_capacitance_pf(part.value)
        capacitance = None if picofarads is None else Fraction(picofarads) / 10**12
        passed = capacitance is not None and (
            exact_measure(member.minimum_nominal_capacitance_f)
            <= capacitance
            <= exact_measure(member.maximum_nominal_capacitance_f)
        )
        checks.append(
            ElectricalCheck(
                id=check_id,
                status="PASS" if passed else "FAIL",
                detail=f"Native nominal capacitance for {requirement.reference} must fit the reviewed range. Basis: {member.nominal_capacitance_basis}.",
                observed=None if capacitance is None else finite_fraction_display(capacitance),
                unit="F",
            )
        )
    return tuple(checks)
