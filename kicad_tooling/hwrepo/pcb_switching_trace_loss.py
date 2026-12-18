"""Reviewed uniform DC loss bounds for uniquely resolved switching traces."""

from fractions import Fraction

from pydantic import Field, model_validator

from .model_primitives import (
    ElectricalPositive,
    NonEmptyText,
    NonNegativeCount,
    PositiveCount,
    StrictModel,
)
from .rating_utilization import exact_measure, finite_fraction_display


class SwitchingTraceLossScope(StrictModel):
    """Reviewed hot copper and current bounds for one trace edge."""

    maximum_current_a: ElectricalPositive
    minimum_finished_thickness_um: PositiveCount
    maximum_resistivity_nanoohm_m: ElectricalPositive
    maximum_drop_v: ElectricalPositive | None = None
    maximum_loss_w: ElectricalPositive | None = None
    maximum_current_density_a_per_mm2: ElectricalPositive | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    current_density_basis: NonEmptyText | None = Field(default=None, exclude_if=lambda v: v is None)
    basis: NonEmptyText
    maximum_width_loss_nm: NonNegativeCount = Field(default=0, exclude_if=lambda v: v == 0)
    width_loss_basis: NonEmptyText | None = Field(default=None, exclude_if=lambda v: v is None)

    @model_validator(mode="after")
    def require_limit(self) -> "SwitchingTraceLossScope":
        if (
            self.maximum_drop_v is None
            and self.maximum_loss_w is None
            and self.maximum_current_density_a_per_mm2 is None
        ):
            raise ValueError(
                "Switching trace screening requires a drop, power or current-density limit"
            )
        if bool(self.maximum_width_loss_nm) != (self.width_loss_basis is not None):
            raise ValueError("Trace width loss requires a positive bound and reviewed basis")
        if (self.maximum_current_density_a_per_mm2 is None) != (self.current_density_basis is None):
            raise ValueError("Trace current density requires a reviewed basis")
        return self

    def resistance_bound(
        self, lengths_nm: tuple[int, ...], widths_nm: tuple[int, ...]
    ) -> Fraction | None:
        """Bound series resistance using native widths and conservative lengths."""
        if (
            not lengths_nm
            or len(lengths_nm) != len(widths_nm)
            or min(widths_nm) <= self.maximum_width_loss_nm
        ):
            return None
        if min(lengths_nm) <= 0:
            return None
        return sum(
            (
                exact_measure(self.maximum_resistivity_nanoohm_m)
                * (length + 1)
                / ((width - self.maximum_width_loss_nm) * self.minimum_finished_thickness_um * 1000)
                for length, width in zip(lengths_nm, widths_nm, strict=True)
            ),
            Fraction(0),
        )

    def satisfied(self, lengths_nm: tuple[int, ...], widths_nm: tuple[int, ...]) -> bool:
        """Compare the uniform DC resistance bound with reviewed limits."""
        resistance = self.resistance_bound(lengths_nm, widths_nm)
        if resistance is None:
            return False
        current = exact_measure(self.maximum_current_a)
        if self.maximum_current_density_a_per_mm2 is not None and any(
            current * 1_000_000_000
            > (width - self.maximum_width_loss_nm)
            * self.minimum_finished_thickness_um
            * exact_measure(self.maximum_current_density_a_per_mm2)
            for width in widths_nm
        ):
            return False
        return (
            self.maximum_drop_v is None
            or current * resistance <= exact_measure(self.maximum_drop_v)
        ) and (
            self.maximum_loss_w is None
            or current**2 * resistance <= exact_measure(self.maximum_loss_w)
        )

    def measurement_text(self, lengths_nm: tuple[int, ...], widths_nm: tuple[int, ...]) -> str:
        """Render bounded resistance, voltage drop and power for review."""
        resistance = self.resistance_bound(lengths_nm, widths_nm)
        if resistance is None:
            return "unavailable"
        current = exact_measure(self.maximum_current_a)
        values = (("ohm", resistance), ("V", current * resistance), ("W", current**2 * resistance))
        return ", ".join(
            f"{display:.6g} {unit}"
            if (display := finite_fraction_display(value)) is not None
            else f"outside report range {unit}"
            for unit, value in values
        )
