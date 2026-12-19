"""Reviewed steady-state connector contact temperature bounds."""

from .connector_contact_loss import ConnectorContactLossLimit
from .electrical_report_models import ElectricalCheck
from .model_primitives import ElectricalPositive, FiniteMeasure, NonEmptyText, StrictModel
from .rating_utilization import exact_measure, finite_fraction_display


class ConnectorContactThermalLimit(StrictModel):
    """Board-specific thermal resistance and temperature limits."""

    maximum_ambient_c: FiniteMeasure
    maximum_contact_temperature_c: FiniteMeasure
    thermal_resistance_c_per_w: ElectricalPositive
    basis: NonEmptyText


def connector_contact_thermal_check(
    loss: ConnectorContactLossLimit,
    thermal: ConnectorContactThermalLimit,
    current_a: float,
    check_id: str,
    pin: str,
    *,
    applicable: bool,
) -> ElectricalCheck:
    """Compare ambient plus conservative contact loss times thermal resistance."""
    if not applicable:
        return ElectricalCheck(
            id=check_id,
            status="NOT_APPLICABLE",
            detail="Contact temperature requires verified native contact assignment.",
        )
    power = exact_measure(current_a) ** 2 * exact_measure(loss.maximum_resistance_ohms)
    temperature = exact_measure(thermal.maximum_ambient_c) + power * exact_measure(
        thermal.thermal_resistance_c_per_w
    )
    display = finite_fraction_display(temperature)
    return ElectricalCheck(
        id=check_id,
        status="PASS"
        if temperature <= exact_measure(thermal.maximum_contact_temperature_c)
        else "FAIL",
        detail=(
            f"{pin}: reviewed steady-state contact temperature "
            f"{display if display is not None else 'above report range'} °C against "
            f"{thermal.maximum_contact_temperature_c:g} °C. Basis: {thermal.basis}."
        ),
        observed=display,
        unit="°C",
    )
