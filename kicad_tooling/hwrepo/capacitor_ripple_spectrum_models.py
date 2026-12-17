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
    maximum_esr_ohm: ElectricalPositive | None = None
    basis: NonEmptyText

    @model_validator(mode="after")
    def ordered_band(self) -> "CapacitorRippleBand":
        if self.maximum_hz < self.minimum_hz:
            raise ValueError("Ripple band frequency bounds must be ordered")
        return self


class CapacitorRippleSpectrum(StrictModel):
    """Reviewed disjoint bands and optional total-current and loss allowances."""

    bands: Annotated[tuple[CapacitorRippleBand, ...], Field(min_length=1)]
    allowable_loss_w: ElectricalPositive | None = None
    allowance_basis: NonEmptyText | None = None
    spectrum_basis: NonEmptyText
    allowable_total_current_a_rms: ElectricalPositive | None = None
    total_current_rating_basis: NonEmptyText | None = None

    @model_validator(mode="after")
    def nonoverlapping_bands(self) -> "CapacitorRippleSpectrum":
        if (self.allowable_loss_w is None) != (self.allowance_basis is None):
            raise ValueError("Ripple loss allowance requires its rating basis")
        if self.allowable_loss_w is None and self.allowable_total_current_a_rms is None:
            raise ValueError("Ripple spectrum requires a loss or total-current allowance")
        if self.allowable_loss_w is not None and any(
            band.maximum_esr_ohm is None for band in self.bands
        ):
            raise ValueError("Ripple loss comparison requires ESR for every band")
        if self.allowable_loss_w is None and any(
            band.maximum_esr_ohm is not None for band in self.bands
        ):
            raise ValueError("Band ESR requires a ripple loss allowance")
        if (self.allowable_total_current_a_rms is None) != (
            self.total_current_rating_basis is None
        ):
            raise ValueError("Total ripple current allowance requires its rating basis")
        ordered = sorted(self.bands, key=lambda band: band.minimum_hz)
        if any(a.maximum_hz >= b.minimum_hz for a, b in pairwise(ordered)):
            raise ValueError("Ripple frequency bands must not overlap")
        return self
