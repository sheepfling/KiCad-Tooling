"""Reviewed frequency-band bounds for capacitor ripple dissipation."""

from itertools import pairwise
from typing import Annotated

from pydantic import Field, model_validator

from .capacitor_endurance_models import CapacitorEnduranceScope
from .capacitor_ripple_frequency_range import CapacitorRippleFrequencyRange
from .capacitor_ripple_thermal_models import CapacitorRippleThermal
from .capacitor_ripple_voltage_models import CapacitorRippleVoltageEnvelope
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
    required_frequency_hz: tuple[ElectricalPositive, ...] = Field(
        default=(), exclude_if=lambda value: not value
    )
    frequency_inventory_basis: NonEmptyText | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    required_frequency_ranges: tuple[CapacitorRippleFrequencyRange, ...] = Field(
        default=(), exclude_if=lambda value: not value
    )
    thermal: CapacitorRippleThermal | None = Field(default=None, exclude_if=lambda v: v is None)
    voltage_envelope: CapacitorRippleVoltageEnvelope | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    endurance: CapacitorEnduranceScope | None = Field(default=None, exclude_if=lambda v: v is None)

    @model_validator(mode="after")
    def nonoverlapping_bands(self) -> "CapacitorRippleSpectrum":
        if bool(self.required_frequency_hz) != (self.frequency_inventory_basis is not None):
            raise ValueError("Required ripple frequencies need an inventory basis")
        if len(set(self.required_frequency_hz)) != len(self.required_frequency_hz):
            raise ValueError("Required ripple frequencies must be unique")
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
        if self.thermal is not None and self.allowable_loss_w is None:
            raise ValueError("Ripple thermal screening requires band ESR and a loss allowance")
        if self.endurance is not None and self.thermal is None:
            raise ValueError("Ripple endurance requires a reviewed thermal model")
        if (self.allowable_total_current_a_rms is None) != (
            self.total_current_rating_basis is None
        ):
            raise ValueError("Total ripple current allowance requires its rating basis")
        ordered = sorted(self.bands, key=lambda band: band.minimum_hz)
        if any(a.maximum_hz >= b.minimum_hz for a, b in pairwise(ordered)):
            raise ValueError("Ripple frequency bands must not overlap")
        return self
