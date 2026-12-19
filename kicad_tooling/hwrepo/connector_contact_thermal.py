"""Reviewed steady-state connector contact temperature bounds."""

from pydantic import Field, model_validator

from .connector_contact_loss import ConnectorContactLossLimit
from .connector_contact_pulse import ConnectorContactPulseLimit
from .connector_contact_repetition import (
    ConnectorContactRepetitionLimit,
    contact_train_mean_square,
)
from .connector_loaded_contact_models import ConnectorLoadedContactPopulation, FiniteTemperature
from .electrical_report_models import ElectricalCheck
from .model_primitives import ElectricalPositive, NonEmptyText, NonNegativeMeasure, StrictModel
from .rating_utilization import exact_measure, finite_fraction_display


class ConnectorContactThermalLimit(StrictModel):
    """Board-specific thermal resistance and temperature limits."""

    maximum_ambient_c: FiniteTemperature
    maximum_contact_temperature_c: FiniteTemperature
    thermal_resistance_c_per_w: ElectricalPositive
    basis: NonEmptyText
    maximum_external_heat_w: NonNegativeMeasure | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    external_heat_basis: NonEmptyText | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def external_heat_requires_basis(self) -> "ConnectorContactThermalLimit":
        if (self.maximum_external_heat_w is None) != (self.external_heat_basis is None):
            raise ValueError("External contact heat requires both a bound and basis")
        return self


def connector_contact_thermal_check(
    loss: ConnectorContactLossLimit,
    thermal: ConnectorContactThermalLimit,
    current_a: float,
    check_id: str,
    pin: str,
    *,
    applicable: bool,
    pulse: ConnectorContactPulseLimit | None = None,
    repetition: ConnectorContactRepetitionLimit | None = None,
) -> ElectricalCheck:
    """Compare ambient plus conservative contact loss times thermal resistance."""
    if not applicable:
        return ElectricalCheck(
            id=check_id,
            status="NOT_APPLICABLE",
            detail="Contact temperature requires verified native contact assignment.",
        )
    mean_square = exact_measure(current_a) ** 2
    if pulse is not None and repetition is not None:
        if (
            pulse.maximum_pulse_duration_s > pulse.rated_pulse_duration_s
            or repetition.minimum_period_s < repetition.rated_minimum_period_s
            or pulse.maximum_pulse_duration_s > repetition.minimum_period_s
            or pulse.rated_pulse_duration_s > repetition.rated_minimum_period_s
        ):
            return ElectricalCheck(
                id=check_id,
                status="NOT_APPLICABLE",
                detail="Contact temperature requires a valid reviewed pulse train envelope.",
            )
        mean_square = max(mean_square, contact_train_mean_square(pulse, repetition))
    power = mean_square * exact_measure(loss.maximum_resistance_ohms)
    temperature = exact_measure(thermal.maximum_ambient_c) + power * exact_measure(
        thermal.thermal_resistance_c_per_w
    )
    if thermal.maximum_external_heat_w is not None:
        temperature += exact_measure(thermal.maximum_external_heat_w) * exact_measure(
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
            f"{thermal.maximum_contact_temperature_c:g} °C. Basis: {thermal.basis}. "
            f"External heat bound: {thermal.maximum_external_heat_w} W "
            f"({thermal.external_heat_basis or 'not configured'})."
        ),
        observed=display,
        unit="°C",
    )


def connector_thermal_ambient_coverage(
    thermal: ConnectorContactThermalLimit,
    populations: tuple[ConnectorLoadedContactPopulation, ...],
    contact_id: str,
    check_id: str,
) -> ElectricalCheck | None:
    """Require the thermal ambient bound to cover each reviewed population."""
    applicable = tuple(
        population
        for population in populations
        if contact_id.casefold() in {id_.casefold() for id_ in population.contact_ids}
    )
    if not applicable:
        return None
    maximum = max(population.maximum_ambient_c for population in applicable)
    return ElectricalCheck(
        id=check_id,
        status="PASS" if thermal.maximum_ambient_c >= maximum else "FAIL",
        detail=(
            f"Thermal ambient bound {thermal.maximum_ambient_c:g} °C must cover "
            f"reviewed population maximum {maximum:g} °C. Basis: {thermal.basis}."
        ),
        observed=thermal.maximum_ambient_c,
        unit="°C",
    )
