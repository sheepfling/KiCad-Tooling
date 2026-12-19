"""Reviewed resistive loss limits for a connector contact."""

from fractions import Fraction

from pydantic import model_validator

from .electrical_report_models import ElectricalCheck
from .model_primitives import ElectricalPositive, NonEmptyText, NonNegativeMeasure, StrictModel
from .rating_utilization import finite_fraction_display


class ConnectorContactLossLimit(StrictModel):
    """End-of-life contact resistance and allowable losses under reviewed load."""

    maximum_resistance_ohms: NonNegativeMeasure
    maximum_drop_v: ElectricalPositive
    maximum_power_w: ElectricalPositive
    basis: NonEmptyText

    @model_validator(mode="after")
    def positive_resistance(self) -> "ConnectorContactLossLimit":
        if self.maximum_resistance_ohms <= 0:
            raise ValueError("Contact resistance bound must be positive")
        return self


def connector_contact_loss_check(
    limit: ConnectorContactLossLimit, current_a: float, check_id: str, pin: str
) -> ElectricalCheck:
    """Compare conservative I R and I² R losses for one reviewed contact."""
    current = Fraction(str(current_a))
    resistance = Fraction(str(limit.maximum_resistance_ohms))
    if current < 0:
        raise ValueError("Contact current magnitude cannot be negative")
    drop, power = current * resistance, current * current * resistance
    issues: list[str] = []
    if drop > Fraction(str(limit.maximum_drop_v)):
        issues.append("voltage drop exceeds allowance")
    if power > Fraction(str(limit.maximum_power_w)):
        issues.append("dissipation exceeds allowance")
    drop_display, power_display = finite_fraction_display(drop), finite_fraction_display(power)
    drop_text = f"{drop_display:g}" if drop_display is not None else "above report range"
    power_text = f"{power_display:g}" if power_display is not None else "above report range"
    return ElectricalCheck(
        id=check_id,
        status="FAIL" if issues else "PASS",
        detail=(
            f"{pin}: {drop_text} V drop and {power_text} W dissipation at "
            f"{current_a:g} A, {limit.maximum_resistance_ohms:g} Ω. "
            f"Limits {limit.maximum_drop_v:g} V and {limit.maximum_power_w:g} W. "
            f"{'; '.join(issues) if issues else 'Within reviewed limits'}. Basis: {limit.basis}."
        ),
    )
