"""Bind a contact derating curve to its reviewed thermal reference."""

from fractions import Fraction

from .connector_contact_rating_models import ConnectorContactCurrentRequirement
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
    if not applicable or thermal is None or loss is None:
        return ElectricalCheck(
            id=check_id,
            status="NOT_APPLICABLE",
            detail="Verified contact and steady-state thermal evidence are required.",
        )
    temperature = Fraction(str(thermal.maximum_ambient_c))
    if curve.thermal_reference == "contact":
        current = exact_measure(contact.maximum_expected_current_a)
        if contact.pulse_limit is not None and contact.repetition_limit is not None:
            from .connector_contact_repetition import contact_train_mean_square

            pulse, repetition = contact.pulse_limit, contact.repetition_limit
            if (
                pulse.maximum_pulse_duration_s > pulse.rated_pulse_duration_s
                or repetition.minimum_period_s < repetition.rated_minimum_period_s
                or pulse.maximum_pulse_duration_s > repetition.minimum_period_s
                or pulse.rated_pulse_duration_s > repetition.rated_minimum_period_s
            ):
                return ElectricalCheck(
                    id=check_id,
                    status="NOT_APPLICABLE",
                    detail="The reviewed pulse train does not establish steady-state heating.",
                )
            mean_square = max(current**2, contact_train_mean_square(pulse, repetition))
        else:
            mean_square = current**2
        power = mean_square * exact_measure(loss.maximum_resistance_ohms)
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
