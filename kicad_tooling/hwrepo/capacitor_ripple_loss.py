"""Shared exact capacitor ripple dissipation calculation."""

from fractions import Fraction

from .capacitor_ripple_spectrum_models import CapacitorRippleSpectrum
from .rating_utilization import exact_measure


def ripple_band_loss(spectrum: CapacitorRippleSpectrum) -> Fraction:
    """Sum I²ESR for a spectrum with complete reviewed ESR bounds."""
    if any(band.maximum_esr_ohm is None for band in spectrum.bands):
        raise ValueError("Ripple loss requires ESR for every band")
    return sum(
        (
            exact_measure(band.maximum_current_a_rms) ** 2 * exact_measure(band.maximum_esr_ohm)
            for band in spectrum.bands
            if band.maximum_esr_ohm is not None
        ),
        Fraction(0),
    )
