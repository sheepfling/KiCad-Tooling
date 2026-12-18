"""Conservative project-authored DC via barrel cross-section screen."""

from fractions import Fraction

from pydantic import Field, model_validator

from .model_primitives import (
    ElectricalPositive,
    NonEmptyText,
    NonNegativeCount,
    PositiveCount,
    StrictModel,
)
from .pcb_via_dc_loss import PcbViaDcLossLimit
from .rating_utilization import exact_measure, finite_fraction_display

# A lower bound on pi keeps the estimated area conservative.
_PI_LOWER = Fraction(3141592653589793, 1_000_000_000_000_000)


class PcbViaBarrelScreen(StrictModel):
    """Reviewed per-via current and finished plated-barrel assumptions."""

    basis: NonEmptyText
    conditions: NonEmptyText
    maximum_current_per_via_a: ElectricalPositive
    minimum_radial_plating_nm: PositiveCount
    maximum_bore_reduction_nm: NonNegativeCount
    maximum_current_density_a_per_mm2: ElectricalPositive | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    dc_loss_limit: PcbViaDcLossLimit | None = Field(default=None, exclude_if=lambda v: v is None)

    @model_validator(mode="after")
    def require_limit(self) -> "PcbViaBarrelScreen":
        if self.maximum_current_density_a_per_mm2 is None and self.dc_loss_limit is None:
            raise ValueError("A via barrel screen requires a density or DC loss limit")
        return self

    def area_nm2(self, drill_nm: int) -> Fraction | None:
        """Bound the annular barrel area using the reviewed minimum dimensions."""
        bore = drill_nm - self.maximum_bore_reduction_nm
        if bore <= 0:
            return None
        plating = self.minimum_radial_plating_nm
        return _PI_LOWER * (bore * plating + plating * plating)

    def density_satisfied(self, drill_nm: int) -> bool:
        """Compare uniform DC current density with the authored inclusive limit."""
        area = self.area_nm2(drill_nm)
        if area is None or self.maximum_current_density_a_per_mm2 is None:
            return False
        required = exact_measure(self.maximum_current_per_via_a) * 1_000_000_000_000
        limit = exact_measure(self.maximum_current_density_a_per_mm2)
        return required <= area * limit

    def density_text(self, drill_nm: int) -> str:
        """Render the conservative uniform density for the observed bore."""
        area = self.area_nm2(drill_nm)
        if area is None:
            return "unavailable"
        density = exact_measure(self.maximum_current_per_via_a) * 1_000_000_000_000 / area
        display = finite_fraction_display(density)
        return f"{display:.6g} A/mm²" if display is not None else "outside report range A/mm²"

    def bank_eligible(self, drill_nm: int) -> bool:
        """Require both barrel density and any reviewed DC loss limits."""
        return self.satisfied(drill_nm) and (
            self.dc_loss_limit is None
            or self.dc_loss_limit.satisfied(self.area_nm2(drill_nm), self.maximum_current_per_via_a)
        )

    def satisfied(self, drill_nm: int) -> bool:
        """Check geometry and any requested density limit."""
        return self.area_nm2(drill_nm) is not None and (
            self.maximum_current_density_a_per_mm2 is None or self.density_satisfied(drill_nm)
        )
