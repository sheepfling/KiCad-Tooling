"""Reviewed frequency-band bounds for capacitor ripple dissipation."""

from itertools import pairwise
from typing import Annotated

from pydantic import Field, model_validator

from .model_primitives import ElectricalPositive, NonEmptyText, NonNegativeMeasure, StrictModel


class CapacitorRippleBand(StrictModel):
    """One nonoverlapping frequency band with a conservative RMS and ESR bound."""

    minimum_hz: ElectricalPositive
    maximum_hz: ElectricalPositive
    maximum_current_a_rms: NonNegativeMeasure
    maximum_esr_ohm: ElectricalPositive
    basis: NonEmptyText

    @model_validator(mode="after")
    def ordered_band(self) -> "CapacitorRippleBand":
        if self.maximum_hz < self.minimum_hz:
            raise ValueError("Ripple band frequency bounds must be ordered")
        return self


class CapacitorRippleSpectrum(StrictModel):
    """Reviewed disjoint bands and the allowable total resistive loss."""

    bands: Annotated[tuple[CapacitorRippleBand, ...], Field(min_length=1)]
    allowable_loss_w: ElectricalPositive
    allowance_basis: NonEmptyText
    spectrum_basis: NonEmptyText
    allowable_total_current_a_rms: ElectricalPositive | None = None
    total_current_rating_basis: NonEmptyText | None = None

    @model_validator(mode="after")
    def nonoverlapping_bands(self) -> "CapacitorRippleSpectrum":
        if (self.allowable_total_current_a_rms is None) != (
            self.total_current_rating_basis is None
        ):
            raise ValueError("Total ripple current allowance requires its rating basis")
        ordered = sorted(self.bands, key=lambda band: band.minimum_hz)
        if any(a.maximum_hz >= b.minimum_hz for a, b in pairwise(ordered)):
            raise ValueError("Ripple frequency bands must not overlap")
        return self
