"""Check that a derating temperature covers its reviewed thermal reference."""

from fractions import Fraction

from .component_rating_models import ComponentPowerRatingRequirement
from .component_thermal_peak import transient_peak_temperature
from .component_transient_thermal import transient_thermal_checks
from .electrical_report_models import ElectricalCheck
from .rating_utilization import finite_fraction_display


def derating_thermal_link_check(
    requirement: ComponentPowerRatingRequirement, base: str, evidence_matches: bool
) -> ElectricalCheck | None:
    """Compare the curve temperature with the explicitly selected thermal node."""
    curve = requirement.power_derating
    if curve is None or curve.thermal_reference is None:
        return None
    check_id = f"{base}/derating-thermal-reference"
    if curve.thermal_reference == "component-peak":
        transient = requirement.transient_thermal
        if not evidence_matches or transient is None:
            return ElectricalCheck(
                id=check_id,
                status="NOT_APPLICABLE",
                detail="Native identity and transient thermal evidence are required.",
            )
        thermal_checks = transient_thermal_checks(requirement, base, evidence_matches)
        if any(
            check.status != "PASS"
            for check in thermal_checks
            if check.id.endswith(("/transient-thermal-scope", "/transient-initial-temperature"))
        ):
            return ElectricalCheck(
                id=check_id,
                status="NOT_APPLICABLE",
                detail="Applicable transient impedance and initial temperature are required.",
            )
        temperature = transient_peak_temperature(transient)
        return ElectricalCheck(
            id=check_id,
            status="PASS"
            if temperature <= Fraction(str(curve.maximum_operating_temperature_c))
            else "FAIL",
            detail=(
                f"Reviewed component peak {temperature} °C must fit the curve evaluation at "
                f"{curve.maximum_operating_temperature_c:g} °C. Basis: {curve.temperature_basis}."
            ),
            observed=finite_fraction_display(temperature),
            unit="°C",
        )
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
