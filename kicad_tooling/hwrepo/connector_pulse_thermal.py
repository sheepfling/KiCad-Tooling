"""Reviewed single-pulse thermal impedance for a connector contact."""

from fractions import Fraction
from typing import Literal

from pydantic import Field

from .connector_contact_loss import ConnectorContactLossLimit
from .connector_contact_pulse import ConnectorContactPulseLimit
from .connector_loaded_contact_models import FiniteTemperature
from .electrical_report_models import ElectricalCheck
from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel
from .rating_utilization import exact_measure, finite_fraction_display


class ConnectorPulseThermalBudget(StrictModel):
    """An independently reviewed initial temperature and impedance envelope."""

    maximum_initial_temperature_c: FiniteTemperature
    maximum_contact_temperature_c: FiniteTemperature
    impedance_valid_duration_s: ElectricalPositive
    maximum_impedance_c_per_w: ElectricalPositive
    initial_temperature_basis: NonEmptyText
    impedance_basis: NonEmptyText
    initial_thermal_reference: Literal["steady-state"] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )


def connector_pulse_thermal_checks(
    loss: ConnectorContactLossLimit,
    pulse: ConnectorContactPulseLimit,
    budget: ConnectorPulseThermalBudget,
    base: str,
    *,
    applicable: bool,
    contact_temperature_ceiling_c: float | None = None,
    repeated: bool,
) -> tuple[ElectricalCheck, ...]:
    """Bound peak temperature for a single rectangular pulse within reviewed scope."""
    scope_id, temperature_id = f"{base}/scope", f"{base}/temperature"
    if not applicable:
        return tuple(
            ElectricalCheck(
                id=id_, status="NOT_APPLICABLE", detail="Native contact evidence differs."
            )
            for id_ in (scope_id, temperature_id)
        )
    scope_ok = (
        not repeated
        and pulse.maximum_pulse_duration_s <= pulse.rated_pulse_duration_s
        and pulse.maximum_pulse_duration_s <= budget.impedance_valid_duration_s
    )
    scope = ElectricalCheck(
        id=scope_id,
        status="PASS" if scope_ok else "FAIL",
        detail=(
            f"Single pulse duration {pulse.maximum_pulse_duration_s:g} s against "
            f"reviewed impedance duration {budget.impedance_valid_duration_s:g} s. "
            f"Basis: {budget.impedance_basis}."
        ),
    )
    if not scope_ok:
        return scope, ElectricalCheck(
            id=temperature_id,
            status="NOT_APPLICABLE",
            detail="Single-pulse impedance does not cover the requested pulse or repetition.",
        )
    power = exact_measure(pulse.maximum_pulse_current_a) ** 2 * exact_measure(
        loss.maximum_resistance_ohms
    )
    temperature = Fraction(str(budget.maximum_initial_temperature_c)) + power * exact_measure(
        budget.maximum_impedance_c_per_w
    )
    ceiling = Fraction(str(budget.maximum_contact_temperature_c))
    if contact_temperature_ceiling_c is not None:
        ceiling = min(ceiling, Fraction(str(contact_temperature_ceiling_c)))
    return scope, ElectricalCheck(
        id=temperature_id,
        status="PASS" if temperature <= ceiling else "FAIL",
        detail=(
            f"Peak contact temperature from I²R and reviewed impedance versus "
            f"{ceiling} °C effective ceiling. "
            f"Initial basis: {budget.initial_temperature_basis}. "
            f"Impedance basis: {budget.impedance_basis}."
        ),
        observed=finite_fraction_display(temperature),
        unit="°C",
    )
