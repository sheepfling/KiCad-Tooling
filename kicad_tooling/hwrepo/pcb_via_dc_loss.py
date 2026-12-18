"""Reviewed uniform DC loss limits for a single plated via barrel."""

from fractions import Fraction

from pydantic import model_validator

from .model_primitives import ElectricalPositive, NonEmptyText, PositiveCount, StrictModel
from .rating_utilization import exact_measure


class PcbViaDcLossLimit(StrictModel):
    """Material and length bounds at the reviewed operating temperature."""

    basis: NonEmptyText
    maximum_resistivity_nanoohm_m: ElectricalPositive
    maximum_barrel_length_um: PositiveCount
    maximum_drop_v: ElectricalPositive | None = None
    maximum_loss_w: ElectricalPositive | None = None

    @model_validator(mode="after")
    def require_limit(self) -> "PcbViaDcLossLimit":
        if self.maximum_drop_v is None and self.maximum_loss_w is None:
            raise ValueError("A via DC loss screen requires a drop or dissipation limit")
        return self

    def satisfied(self, area_nm2: Fraction | None, current_a: float) -> bool:
        """Compare conservative resistance, drop and power using exact arithmetic."""
        if area_nm2 is None or area_nm2 <= 0:
            return False
        resistance = (
            exact_measure(self.maximum_resistivity_nanoohm_m)
            * self.maximum_barrel_length_um
            * 1000
            / area_nm2
        )
        current = exact_measure(current_a)
        return (
            self.maximum_drop_v is None
            or current * resistance <= exact_measure(self.maximum_drop_v)
        ) and (
            self.maximum_loss_w is None
            or current * current * resistance <= exact_measure(self.maximum_loss_w)
        )
