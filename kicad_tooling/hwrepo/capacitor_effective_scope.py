"""Bind capacitor calculation assumptions to the native nominal value."""

from fractions import Fraction

from .capacitance_values import parse_capacitance_pf
from .casefold_mapping_lookup import lookup_unique_casefold
from .component_rating_models import ComponentVoltageRatingRequirement
from .electrical_report_models import ElectricalCheck
from .netlist_contract_models import NetlistContract
from .rating_utilization import exact_measure, finite_fraction_display


def effective_capacitance_check(
    requirement: ComponentVoltageRatingRequirement,
    observed: NetlistContract,
    base: str,
    applicable: bool,
) -> ElectricalCheck | None:
    """Check every configured capacitor envelope against reviewed effective bounds."""
    scope = requirement.effective_capacitance_scope
    if scope is None:
        return None
    check_id = f"{base}/effective-capacitance-scope"
    if not applicable:
        return ElectricalCheck(
            id=check_id, status="NOT_APPLICABLE", detail="Native capacitor identity or pins differ."
        )
    component = lookup_unique_casefold(observed.components, requirement.reference)
    nominal_pf = None if component is None else parse_capacitance_pf(component.value)
    if nominal_pf is None:
        return ElectricalCheck(
            id=check_id,
            status="FAIL",
            detail="Native nominal capacitance is unavailable or unsupported.",
        )
    nominal = Fraction(nominal_pf) / 10**12
    tolerance = exact_measure(scope.tolerance_fraction)
    minimum = nominal * (1 - tolerance) * exact_measure(scope.minimum_effective_factor)
    maximum = nominal * (1 + tolerance) * exact_measure(scope.maximum_effective_factor)
    claims: list[tuple[str, bool]] = []
    for name, bound in (
        ("charge", requirement.rc_charge.maximum_capacitance_f if requirement.rc_charge else None),
        (
            "discharge",
            requirement.discharge_time.maximum_effective_capacitance_f
            if requirement.discharge_time
            else None,
        ),
        (
            "stored-charge",
            requirement.stored_charge_limit.maximum_effective_capacitance_f
            if requirement.stored_charge_limit
            else None,
        ),
        (
            "stored-energy",
            requirement.stored_energy_limit.maximum_effective_capacitance_f
            if requirement.stored_energy_limit
            else None,
        ),
        (
            "ramp",
            requirement.charging_envelope.maximum_capacitance_f
            if requirement.charging_envelope
            else None,
        ),
    ):
        if bound is not None:
            claims.append((name, exact_measure(bound) >= maximum))
    for name, bound in (
        (
            "hold-up",
            requirement.hold_up_envelope.minimum_effective_capacitance_f
            if requirement.hold_up_envelope
            else None,
        ),
        (
            "constant-power",
            requirement.constant_power_hold_up.minimum_effective_capacitance_f
            if requirement.constant_power_hold_up
            else None,
        ),
    ):
        if bound is not None:
            claims.append((name, exact_measure(bound) <= minimum))
    failures = tuple(name for name, passed in claims if not passed)
    return ElectricalCheck(
        id=check_id,
        status="FAIL" if failures else "PASS",
        detail=(
            f"Reviewed effective range {finite_fraction_display(minimum)}–"
            f"{finite_fraction_display(maximum)} F must cover the configured calculation bounds. "
            f"Unsupported bounds: {', '.join(failures) or 'none'}. "
            f"Tolerance: {scope.tolerance_basis}. Effective factors: {scope.effective_factor_basis}."
        ),
        unit="F",
    )
