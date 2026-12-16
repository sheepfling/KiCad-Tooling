"""Compare steady-state component temperature using reviewed thermal bounds."""

from decimal import Decimal
from fractions import Fraction
from math import isfinite

from .component_rating_models import ComponentPowerRatingRequirement
from .electrical_report_models import ElectricalCheck


def component_thermal_check(
    requirement: ComponentPowerRatingRequirement, base: str, evidence_matches: bool
) -> ElectricalCheck | None:
    """Evaluate ambient plus dissipation times thermal resistance for a matched part."""
    budget = requirement.thermal_budget
    if budget is None:
        return None
    check_id = f"{base}/thermal-budget"
    if not evidence_matches:
        return ElectricalCheck(
            id=check_id,
            status="NOT_APPLICABLE",
            detail="Thermal budget was not compared because native identity or pins differ.",
        )
    ambient = Fraction(Decimal(str(budget.maximum_ambient_c)))
    power = Fraction(Decimal(str(requirement.maximum_expected_power_w)))
    resistance = Fraction(Decimal(str(budget.thermal_resistance_c_per_w)))
    limit = Fraction(Decimal(str(budget.maximum_component_c)))
    temperature = ambient + power * resistance
    try:
        display = float(temperature)
    except OverflowError:
        display = float("inf")
    observed = display if isfinite(display) else None
    return ElectricalCheck(
        id=check_id,
        status="PASS" if temperature <= limit else "FAIL",
        detail=(
            f"{budget.maximum_ambient_c:g} C ambient plus {requirement.maximum_expected_power_w:g} W "
            f"times {budget.thermal_resistance_c_per_w:g} C/W against "
            f"{budget.maximum_component_c:g} C component limit. "
            f"Thermal model: {budget.thermal_model_basis}. Power basis: {requirement.stress_basis}."
        ),
        observed=observed,
        unit="C",
    )
