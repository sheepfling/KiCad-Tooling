"""Check that a derating temperature covers its reviewed thermal reference."""

from fractions import Fraction

from .component_rating_models import ComponentPowerRatingRequirement
from .electrical_report_models import ElectricalCheck


def derating_thermal_link_check(
    requirement: ComponentPowerRatingRequirement, base: str, evidence_matches: bool
) -> ElectricalCheck | None:
    """Compare the curve temperature with the explicitly selected thermal node."""
    curve = requirement.power_derating
    if curve is None or curve.thermal_reference is None:
        return None
    check_id = f"{base}/derating-thermal-reference"
    thermal = requirement.thermal_budget
    if not evidence_matches or thermal is None:
        return ElectricalCheck(
            id=check_id,
            status="NOT_APPLICABLE",
            detail="Matching native identity and a steady-state thermal budget are required.",
        )
    temperature = Fraction(str(thermal.maximum_ambient_c))
    if curve.thermal_reference == "component":
        temperature += Fraction(str(requirement.maximum_expected_power_w)) * Fraction(
            str(thermal.thermal_resistance_c_per_w)
        )
    return ElectricalCheck(
        id=check_id,
        status="PASS"
        if temperature <= Fraction(str(curve.maximum_operating_temperature_c))
        else "FAIL",
        detail=(
            f"Reviewed {curve.thermal_reference} temperature {temperature} °C must be covered by "
            f"the curve evaluation at {curve.maximum_operating_temperature_c:g} °C. "
            f"Temperature basis: {curve.temperature_basis}. Thermal model: {thermal.thermal_model_basis}."
        ),
    )
