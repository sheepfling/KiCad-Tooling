"""Reviewed bounds for resistive bridges around a mapped capacitor."""

from .resistor_bypass_models import ResistorBypassScreen


class CapacitorResistiveBypass(ResistorBypassScreen):
    """Limit the capacitor resistor-chain screen to reviewed bounds."""
