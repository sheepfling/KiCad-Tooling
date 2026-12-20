"""Bind a contact derating curve to its reviewed thermal reference."""

from fractions import Fraction

from .connector_contact_rating_models import ConnectorContactCurrentRequirement
from .connector_periodic_thermal import connector_periodic_thermal_checks
from .connector_pulse_resistance import transient_contact_loss
from .connector_pulse_thermal import connector_pulse_thermal_checks
from .connector_steady_current import connector_steady_mean_square
from .connector_thermal_initial import connector_initial_temperature_check
from .electrical_report_models import ElectricalCheck
from .rating_utilization import exact_measure, finite_fraction_display


def connector_derating_thermal_link(
    contact: ConnectorContactCurrentRequirement, base: str, *, applicable: bool
) -> ElectricalCheck | None:
    """Check that the curve temperature covers the specified thermal node."""
    curve = contact.current_derating
    if curve is None or curve.thermal_reference is None:
        return None
    check_id = f"{base}/thermal-reference"
    thermal, loss = contact.thermal_limit, contact.loss_limit
    if (
        not applicable
        or loss is None
        or (thermal is None and curve.thermal_reference != "contact-peak")
    ):
        return ElectricalCheck(
            id=check_id,
            status="NOT_APPLICABLE",
            detail="Verified contact and steady-state thermal evidence are required.",
        )
    if curve.thermal_reference == "contact-peak":
        pulse, budget = contact.pulse_limit, contact.pulse_thermal_budget
        if pulse is None or budget is None:
            return ElectricalCheck(
                id=check_id, status="NOT_APPLICABLE", detail="Pulse thermal evidence is required."
            )
        initial = connector_initial_temperature_check(contact, base, applicable=applicable)
        if initial is not None and initial.status != "PASS":
            return ElectricalCheck(
                id=check_id,
                status="NOT_APPLICABLE",
                detail="Valid initial temperature is required.",
            )
        loss = transient_contact_loss(loss, contact.pulse_loss_limit)
        ceiling = thermal.maximum_contact_temperature_c if thermal is not None else None
        if contact.periodic_thermal_budget is not None and contact.repetition_limit is not None:
            checks = connector_periodic_thermal_checks(
                loss,
                pulse,
                contact.repetition_limit,
                budget,
                contact.periodic_thermal_budget,
                base,
                applicable=True,
                contact_temperature_ceiling_c=ceiling,
            )
        else:
            checks = connector_pulse_thermal_checks(
                loss,
                pulse,
                budget,
                base,
                applicable=True,
                repeated=contact.repetition_limit is not None,
                contact_temperature_ceiling_c=ceiling,
            )
        if any(check.status != "PASS" for check in checks):
            return ElectricalCheck(
                id=check_id,
                status="NOT_APPLICABLE",
                detail="Applicable peak impedance and temperature limits are required.",
            )
        peak = exact_measure(pulse.maximum_pulse_current_a) ** 2 * exact_measure(
            loss.maximum_resistance_ohms
        )
        impedance = (
            contact.periodic_thermal_budget.maximum_peak_impedance_c_per_w
            if contact.periodic_thermal_budget is not None
            else budget.maximum_impedance_c_per_w
        )
        temperature = Fraction(str(budget.maximum_initial_temperature_c)) + peak * exact_measure(
            impedance
        )
        return ElectricalCheck(
            id=check_id,
            status="PASS"
            if temperature <= Fraction(str(curve.maximum_operating_temperature_c))
            else "FAIL",
            detail=f"Reviewed contact peak {temperature} °C must fit the curve evaluation temperature. Basis: {curve.temperature_basis}.",
            observed=finite_fraction_display(temperature),
            unit="°C",
        )
    assert thermal is not None
    temperature = Fraction(str(thermal.maximum_ambient_c))
    if curve.thermal_reference == "contact":
        mean_square = connector_steady_mean_square(
            contact.maximum_expected_current_a, contact.pulse_limit, contact.repetition_limit
        )
        if mean_square is None:
            return ElectricalCheck(
                id=check_id,
                status="NOT_APPLICABLE",
                detail="The reviewed pulse train does not establish steady-state heating.",
            )
        heating_loss = (
            transient_contact_loss(loss, contact.pulse_loss_limit)
            if contact.repetition_limit is not None
            else loss
        )
        power = mean_square * exact_measure(heating_loss.maximum_resistance_ohms)
        power += exact_measure(thermal.maximum_external_heat_w or 0)
        temperature += power * exact_measure(thermal.thermal_resistance_c_per_w)
    return ElectricalCheck(
        id=check_id,
        status="PASS"
        if temperature <= Fraction(str(curve.maximum_operating_temperature_c))
        else "FAIL",
        detail=(
            f"Reviewed {curve.thermal_reference} temperature must fit curve evaluation at "
            f"{curve.maximum_operating_temperature_c:g} °C. Basis: {curve.temperature_basis}."
        ),
        observed=finite_fraction_display(temperature),
        unit="°C",
    )
