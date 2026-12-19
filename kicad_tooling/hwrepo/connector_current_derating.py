"""Reviewed temperature-dependent current limits for one connector contact."""

from fractions import Fraction
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .connector_loaded_contact_models import FiniteTemperature
from .electrical_report_models import ElectricalCheck
from .model_primitives import NonEmptyText, NonNegativeMeasure, StrictModel
from .rating_utilization import exact_measure, finite_fraction_display


class ConnectorCurrentDeratingPoint(StrictModel):
    temperature_c: FiniteTemperature
    allowable_current_a: NonNegativeMeasure


class ConnectorCurrentDerating(StrictModel):
    """A reviewed, nonincreasing piecewise-linear contact current curve."""

    maximum_operating_temperature_c: FiniteTemperature
    temperature_basis: NonEmptyText
    curve_basis: NonEmptyText
    thermal_reference: Literal["ambient", "contact", "contact-peak"] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    points: Annotated[tuple[ConnectorCurrentDeratingPoint, ...], Field(min_length=2)]

    @model_validator(mode="after")
    def ordered_curve(self) -> "ConnectorCurrentDerating":
        for left, right in zip(self.points, self.points[1:], strict=False):
            if left.temperature_c >= right.temperature_c:
                raise ValueError("Contact derating temperatures must strictly increase")
            if left.allowable_current_a < right.allowable_current_a:
                raise ValueError("Contact derating current must not increase")
        return self


def contact_derated_current(curve: ConnectorCurrentDerating) -> Fraction | None:
    """Interpolate within the reviewed temperature range without extrapolation."""
    temperature = Fraction(str(curve.maximum_operating_temperature_c))
    for left, right in zip(curve.points, curve.points[1:], strict=False):
        low, high = Fraction(str(left.temperature_c)), Fraction(str(right.temperature_c))
        if low <= temperature <= high:
            start, end = (
                exact_measure(left.allowable_current_a),
                exact_measure(right.allowable_current_a),
            )
            return start + (end - start) * (temperature - low) / (high - low)
    return None


def connector_current_derating_checks(
    curve: ConnectorCurrentDerating,
    current_a: float,
    rated_current_a: float,
    allowable_current_a: float,
    utilization_fraction: float,
    base: str,
    *,
    applicable: bool,
) -> tuple[ElectricalCheck, ...]:
    """Compare current against the smaller reviewed and derated allowances."""
    current = contact_derated_current(curve) if applicable else None
    scope_id, limit_id = f"{base}/scope", f"{base}/current"
    if current is None:
        return (
            ElectricalCheck(
                id=scope_id,
                status="FAIL" if applicable else "NOT_APPLICABLE",
                detail="Reviewed curve does not cover the temperature or native contact differs.",
            ),
            ElectricalCheck(
                id=limit_id, status="NOT_APPLICABLE", detail="Applicable curve is required."
            ),
        )
    allowance = min(current, exact_measure(allowable_current_a)) * exact_measure(
        utilization_fraction
    )
    ceiling_ok = all(
        exact_measure(point.allowable_current_a) <= exact_measure(rated_current_a)
        for point in curve.points
    )
    return (
        ElectricalCheck(
            id=scope_id,
            status="PASS" if ceiling_ok else "FAIL",
            detail=f"Curve must fit source-rated {rated_current_a:g} A. Basis: {curve.curve_basis}.",
        ),
        ElectricalCheck(
            id=limit_id,
            status="PASS" if ceiling_ok and exact_measure(current_a) <= allowance else "FAIL",
            detail=f"Reviewed contact current allowance {allowance} A at "
            f"{curve.maximum_operating_temperature_c:g} °C. "
            f"Temperature basis: {curve.temperature_basis}. Curve: {curve.curve_basis}.",
            observed=finite_fraction_display(allowance),
            unit="A",
        ),
    )
