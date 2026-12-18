"""Reviewed uniform copper trace DC resistance bounds."""

from math import ceil

from pydantic import model_validator

from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel
from .rating_utilization import exact_measure


class PcbTrackDcLossScope(StrictModel):
    """Reviewed path length and hot resistivity for a uniform trace model."""

    maximum_path_length_mm: ElectricalPositive
    maximum_resistivity_nanoohm_m: ElectricalPositive
    maximum_drop_v: ElectricalPositive | None = None
    maximum_loss_w: ElectricalPositive | None = None
    basis: NonEmptyText

    @model_validator(mode="after")
    def require_limit(self) -> "PcbTrackDcLossScope":
        if self.maximum_drop_v is None and self.maximum_loss_w is None:
            raise ValueError("Trace DC loss requires a drop or power limit")
        return self

    def required_width_um(self, current_a: float, thickness_um: int) -> int:
        """Round the width required by both DC limits up to whole micrometers."""
        current = exact_measure(current_a)
        resistance_width = (
            exact_measure(self.maximum_resistivity_nanoohm_m)
            * exact_measure(self.maximum_path_length_mm)
            / thickness_um
        )
        required = 0
        if self.maximum_drop_v is not None:
            required = max(
                required, ceil(current * resistance_width / exact_measure(self.maximum_drop_v))
            )
        if self.maximum_loss_w is not None:
            required = max(
                required, ceil(current**2 * resistance_width / exact_measure(self.maximum_loss_w))
            )
        return required
