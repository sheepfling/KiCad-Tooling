"""Check authored dissipation against independent current and resistance bounds."""

from decimal import Decimal
from fractions import Fraction
from math import isfinite

from .component_rating_models import ComponentPowerRatingRequirement
from .electrical_report_models import ElectricalCheck


def resistive_stress_check(
    requirement: ComponentPowerRatingRequirement, base: str, evidence_matches: bool
) -> ElectricalCheck | None:
    """Require the declared power envelope to cover the conservative I²R bound."""
    stress = requirement.resistive_stress
    if stress is None:
        return None
    check_id = f"{base}/resistive-stress"
    if not evidence_matches:
        return ElectricalCheck(
            id=check_id,
            status="NOT_APPLICABLE",
            detail="Resistive stress was not compared because native identity or pins differ.",
        )
    current = Fraction(Decimal(str(stress.maximum_current_a_rms)))
    resistance = Fraction(Decimal(str(stress.maximum_resistance_ohm)))
    declared = Fraction(Decimal(str(requirement.maximum_expected_power_w)))
    power = current**2 * resistance
    try:
        display = float(power)
    except OverflowError:
        display = float("inf")
    return ElectricalCheck(
        id=check_id,
        status="PASS" if power <= declared else "FAIL",
        detail=(
            f"{stress.maximum_current_a_rms:g} A RMS squared times "
            f"{stress.maximum_resistance_ohm:g} ohm must fit the declared "
            f"{requirement.maximum_expected_power_w:g} W envelope. "
            f"Current basis: {stress.current_basis}. Resistance basis: {stress.resistance_basis}."
        ),
        observed=display if isfinite(display) else None,
        unit="W",
    )
