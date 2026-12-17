"""Derive a conservative width floor from a project-authored current-density limit."""

from fractions import Fraction
from math import ceil

from .model_primitives import ElectricalPositive, NonEmptyText, PositiveCount, StrictModel
from .rating_utilization import exact_measure


class PcbTrackCrossSectionScreen(StrictModel):
    """Reviewed minimum finished thickness and uniform DC current-density limit."""

    basis: NonEmptyText
    conditions: NonEmptyText
    maximum_expected_current_a: ElectricalPositive
    minimum_finished_copper_thickness_um: PositiveCount
    maximum_current_density_a_per_mm2: ElectricalPositive

    @property
    def required_finished_width_um(self) -> int:
        """Round the exact required cross-section upward to whole micrometers."""
        area_um2 = (
            exact_measure(self.maximum_expected_current_a)
            * 1_000_000
            / exact_measure(self.maximum_current_density_a_per_mm2)
        )
        width = area_um2 / self.minimum_finished_copper_thickness_um
        return ceil(Fraction(width))
