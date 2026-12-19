"""Reviewed peak limits for a continuously loaded RC charge path."""

from .capacitor_peak_stress_models import CapacitorPathPeakStress


class CapacitorLoadedChargeStress(CapacitorPathPeakStress):
    """Peak-only allowances. Sustained dissipation has no finite pulse energy."""
