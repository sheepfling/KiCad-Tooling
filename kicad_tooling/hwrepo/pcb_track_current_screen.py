"""Select a project-reviewed width bound for an authored current envelope."""

from __future__ import annotations

from decimal import Decimal
from itertools import pairwise
from typing import Annotated

from pydantic import Field, model_validator

from .model_primitives import ElectricalPositive, NonEmptyText, PositiveCount, StrictModel


class PcbTrackCurrentBand(StrictModel):
    """Minimum nominal width reviewed for currents up to this inclusive bound."""

    maximum_current_a: ElectricalPositive
    minimum_width_um: PositiveCount


class PcbTrackCurrentScreen(StrictModel):
    """Project-owned lookup under stated stack, temperature and operating conditions."""

    basis: NonEmptyText
    conditions: NonEmptyText
    maximum_expected_current_a: ElectricalPositive
    bands: Annotated[tuple[PcbTrackCurrentBand, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def ordered_coverage(self) -> PcbTrackCurrentScreen:
        currents = [Decimal(str(band.maximum_current_a)) for band in self.bands]
        widths = [band.minimum_width_um for band in self.bands]
        if any(a >= b for a, b in pairwise(currents)):
            raise ValueError("Current bands must have strictly increasing current bounds")
        if any(a > b for a, b in pairwise(widths)):
            raise ValueError("Current-band minimum widths must be nondecreasing")
        if Decimal(str(self.maximum_expected_current_a)) > currents[-1]:
            raise ValueError("Current bands must cover the maximum expected current")
        return self

    @property
    def required_width_um(self) -> int:
        """Choose the first reviewed upper bound covering the requested current."""
        current = Decimal(str(self.maximum_expected_current_a))
        return next(
            band.minimum_width_um
            for band in self.bands
            if current <= Decimal(str(band.maximum_current_a))
        )
