"""Reviewed peak impedance for periodic connector contact pulses."""

from fractions import Fraction

from pydantic import Field, model_validator

from .connector_contact_loss import ConnectorContactLossLimit
from .connector_contact_pulse import ConnectorContactPulseLimit
from .connector_contact_repetition import ConnectorContactRepetitionLimit
from .connector_pulse_thermal import ConnectorPulseThermalBudget
from .electrical_report_models import ElectricalCheck
from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel
from .rating_utilization import exact_measure, finite_fraction_display


class ConnectorPeriodicThermalBudget(StrictModel):
    """Peak impedance bound valid for the reviewed periodic waveform."""

    minimum_valid_period_s: ElectricalPositive
    maximum_valid_duration_s: ElectricalPositive
    maximum_peak_impedance_c_per_w: ElectricalPositive
    basis: NonEmptyText
    minimum_valid_off_time_s: ElectricalPositive | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    off_time_basis: NonEmptyText | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def off_time_requires_basis(self) -> "ConnectorPeriodicThermalBudget":
        if (self.minimum_valid_off_time_s is None) != (self.off_time_basis is None):
            raise ValueError("Periodic contact off-time requires a reviewed minimum and basis")
        return self


def connector_periodic_thermal_checks(
    loss: ConnectorContactLossLimit,
    pulse: ConnectorContactPulseLimit,
    repetition: ConnectorContactRepetitionLimit,
    initial: ConnectorPulseThermalBudget,
    periodic: ConnectorPeriodicThermalBudget,
    base: str,
    *,
    applicable: bool,
    contact_temperature_ceiling_c: float | None = None,
) -> tuple[ElectricalCheck, ...]:
    """Compare peak temperature only for an applicable reviewed pulse train."""
    scope_id, temperature_id = f"{base}/scope", f"{base}/temperature"
    if not applicable:
        return tuple(
            ElectricalCheck(
                id=id_, status="NOT_APPLICABLE", detail="Native contact evidence differs."
            )
            for id_ in (scope_id, temperature_id)
        )
    duration = exact_measure(pulse.maximum_pulse_duration_s)
    period = exact_measure(repetition.minimum_period_s)
    scope_ok = (
        duration <= exact_measure(pulse.rated_pulse_duration_s)
        and duration <= exact_measure(periodic.maximum_valid_duration_s)
        and period >= exact_measure(periodic.minimum_valid_period_s)
        and period >= exact_measure(repetition.rated_minimum_period_s)
        and duration <= period
        and exact_measure(pulse.maximum_pulse_current_a)
        >= exact_measure(repetition.maximum_idle_current_a)
    )
    if periodic.minimum_valid_off_time_s is not None:
        scope_ok = scope_ok and period - duration >= exact_measure(
            periodic.minimum_valid_off_time_s
        )
    scope = ElectricalCheck(
        id=scope_id,
        status="PASS" if scope_ok else "FAIL",
        detail=f"Periodic duration and period compared with reviewed impedance scope. {periodic.basis}.",
    )
    if not scope_ok:
        return scope, ElectricalCheck(
            id=temperature_id,
            status="NOT_APPLICABLE",
            detail="Periodic impedance scope is not established.",
        )
    power = exact_measure(pulse.maximum_pulse_current_a) ** 2 * exact_measure(
        loss.maximum_resistance_ohms
    )
    temperature = Fraction(str(initial.maximum_initial_temperature_c)) + power * exact_measure(
        periodic.maximum_peak_impedance_c_per_w
    )
    ceiling = Fraction(str(initial.maximum_contact_temperature_c))
    if contact_temperature_ceiling_c is not None:
        ceiling = min(ceiling, Fraction(str(contact_temperature_ceiling_c)))
    return scope, ElectricalCheck(
        id=temperature_id,
        status="PASS" if temperature <= ceiling else "FAIL",
        detail=(
            f"Periodic peak contact temperature against {ceiling} °C effective ceiling. "
            f"Initial basis: {initial.initial_temperature_basis}. Periodic basis: {periodic.basis}."
        ),
        observed=finite_fraction_display(temperature),
        unit="°C",
    )
