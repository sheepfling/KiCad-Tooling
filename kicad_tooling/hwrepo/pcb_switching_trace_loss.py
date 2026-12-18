"""Reviewed uniform DC loss bounds for uniquely resolved switching traces."""

from fractions import Fraction

from pydantic import model_validator

from .model_primitives import ElectricalPositive, NonEmptyText, PositiveCount, StrictModel
from .rating_utilization import exact_measure


class SwitchingTraceLossScope(StrictModel):
    """Reviewed hot copper and current bounds for one trace edge."""

    maximum_current_a: ElectricalPositive
    minimum_finished_thickness_um: PositiveCount
    maximum_resistivity_nanoohm_m: ElectricalPositive
    maximum_drop_v: ElectricalPositive | None = None
    maximum_loss_w: ElectricalPositive | None = None
    basis: NonEmptyText

    @model_validator(mode="after")
    def require_limit(self) -> "SwitchingTraceLossScope":
        if self.maximum_drop_v is None and self.maximum_loss_w is None:
            raise ValueError("Switching trace loss requires a drop or power limit")
        return self

    def satisfied(self, lengths_nm: tuple[int, ...], widths_nm: tuple[int, ...]) -> bool:
        """Bound series resistance using native widths and conservative lengths."""
        if not lengths_nm or len(lengths_nm) != len(widths_nm) or min(widths_nm) <= 0:
            return False
        resistance = sum(
            (
                exact_measure(self.maximum_resistivity_nanoohm_m)
                * (length + 1)
                / (width * self.minimum_finished_thickness_um * 1000)
                for length, width in zip(lengths_nm, widths_nm, strict=True)
            ),
            Fraction(0),
        )
        current = exact_measure(self.maximum_current_a)
        return (
            self.maximum_drop_v is None
            or current * resistance <= exact_measure(self.maximum_drop_v)
        ) and (
            self.maximum_loss_w is None
            or current**2 * resistance <= exact_measure(self.maximum_loss_w)
        )
