"""Conservative steady-state thermal screening for a reviewed linear regulator."""

from fractions import Fraction

from pydantic import model_validator

from .model_primitives import (
    ElectricalPositive,
    FiniteMeasure,
    NonEmptyText,
    NonNegativeMeasure,
    StrictModel,
)
from .regulator_headroom import RegulatorHeadroomRequirement


class RegulatorThermalRequirement(StrictModel):
    """Reviewed worst-case steady-state thermal assumptions for the board."""

    maximum_load_a: NonNegativeMeasure
    maximum_quiescent_a: NonNegativeMeasure
    maximum_ambient_c: FiniteMeasure
    maximum_theta_ja_c_per_w: ElectricalPositive
    maximum_junction_c: FiniteMeasure
    basis: NonEmptyText

    @model_validator(mode="after")
    def ordered_temperatures(self) -> "RegulatorThermalRequirement":
        if self.maximum_ambient_c > self.maximum_junction_c:
            raise ValueError("Regulator ambient ceiling exceeds junction ceiling")
        return self


def regulator_thermal_bounds(
    thermal: RegulatorThermalRequirement,
    headroom: RegulatorHeadroomRequirement,
    minimum_output: Fraction,
) -> tuple[Fraction, Fraction]:
    """Bound pass-element and quiescent dissipation, then junction temperature.

    This assumes a linear regulator with nonnegative input-to-output drop.
    """
    vin = Fraction(str(headroom.maximum_input_v))
    drop = max(Fraction(0), vin - minimum_output)
    power = drop * Fraction(str(thermal.maximum_load_a)) + vin * Fraction(
        str(thermal.maximum_quiescent_a)
    )
    junction = Fraction(str(thermal.maximum_ambient_c)) + power * Fraction(
        str(thermal.maximum_theta_ja_c_per_w)
    )
    return power, junction


def regulator_thermal_exceeds(
    thermal: RegulatorThermalRequirement,
    headroom: RegulatorHeadroomRequirement,
    minimum_output: Fraction,
) -> bool:
    """Compare exact junction temperature with the reviewed ceiling."""
    _, junction = regulator_thermal_bounds(thermal, headroom, minimum_output)
    return junction > Fraction(str(thermal.maximum_junction_c))


def thermal_load_covers_output(
    thermal: RegulatorThermalRequirement, maximum_output_a: Fraction
) -> bool:
    """Check that the thermal assumption covers the reviewed total output load."""
    return Fraction(str(thermal.maximum_load_a)) >= maximum_output_a
