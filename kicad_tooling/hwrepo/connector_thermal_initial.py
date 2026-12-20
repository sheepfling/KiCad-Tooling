"""Link a pulse initial-temperature bound to reviewed steady-state evidence."""

from fractions import Fraction

from .connector_contact_rating_models import ConnectorContactCurrentRequirement
from .connector_pulse_resistance import transient_contact_loss
from .connector_steady_current import connector_steady_mean_square
from .electrical_report_models import ElectricalCheck
from .rating_utilization import exact_measure, finite_fraction_display


def connector_initial_temperature_check(
    contact: ConnectorContactCurrentRequirement, base: str, *, applicable: bool
) -> ElectricalCheck | None:
    """Require a declared initial bound to cover the contact's steady-state estimate."""
    pulse = contact.pulse_thermal_budget
    if pulse is None or pulse.initial_thermal_reference is None:
        return None
    check_id = f"{base}/initial-temperature"
    thermal, loss = contact.thermal_limit, contact.loss_limit
    if not applicable or thermal is None or loss is None:
        return ElectricalCheck(
            id=check_id,
            status="NOT_APPLICABLE",
            detail="Initial temperature requires verified contact and steady-state thermal evidence.",
        )
    mean_square = connector_steady_mean_square(
        contact.maximum_expected_current_a, contact.pulse_limit, contact.repetition_limit
    )
    if mean_square is None:
        return ElectricalCheck(
            id=check_id,
            status="NOT_APPLICABLE",
            detail="Initial temperature requires a valid reviewed pulse train envelope.",
        )
    heating_loss = (
        transient_contact_loss(loss, contact.pulse_loss_limit)
        if contact.repetition_limit is not None
        else loss
    )
    power = mean_square * exact_measure(heating_loss.maximum_resistance_ohms)
    power += exact_measure(thermal.maximum_external_heat_w or 0)
    steady = Fraction(str(thermal.maximum_ambient_c)) + power * exact_measure(
        thermal.thermal_resistance_c_per_w
    )
    return ElectricalCheck(
        id=check_id,
        status="PASS" if Fraction(str(pulse.maximum_initial_temperature_c)) >= steady else "FAIL",
        detail=(
            f"Declared initial temperature {pulse.maximum_initial_temperature_c:g} °C must cover "
            f"the reviewed steady-state contact estimate. Basis: {thermal.basis}."
        ),
        observed=finite_fraction_display(steady),
        unit="°C",
    )
