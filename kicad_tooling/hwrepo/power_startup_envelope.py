"""Bound simultaneous rectangular startup loads against a continuous limit."""

from fractions import Fraction

from .electrical_simulation_models import PowerRail


def power_current_totals(rail: PowerRail) -> tuple[Fraction, Fraction]:
    """Sum authored decimal currents without binary rounding at limit boundaries."""
    steady = sum((Fraction(str(load.steady_a)) for load in rail.loads), Fraction(0))
    peak = sum(
        (max(Fraction(str(load.startup_a)), Fraction(str(load.steady_a))) for load in rail.loads),
        Fraction(0),
    )
    return steady, peak


def startup_overload_duration(rail: PowerRail) -> float:
    """Return the time until simultaneous startup demand falls to the limit.

    Each load contributes its steady demand throughout and any positive
    startup excess until its declared duration. A steady overload is handled
    separately by the continuous-current check.
    """
    steady, _ = power_current_totals(rail)
    limit = Fraction(str(rail.continuous_limit_a))
    excess_by_duration: dict[float, list[Fraction]] = {}
    for load in rail.loads:
        excess = Fraction(str(load.startup_a)) - Fraction(str(load.steady_a))
        if excess > 0 and load.startup_s > 0:
            excess_by_duration.setdefault(load.startup_s, []).append(excess)
    active: list[Fraction] = []
    duration = 0.0
    for endpoint in sorted(excess_by_duration, reverse=True):
        active.extend(excess_by_duration[endpoint])
        if steady + sum(active, Fraction(0)) > limit:
            duration = max(duration, endpoint)
    return duration


def finite_power_measure(value: Fraction) -> float | None:
    """Return a finite report value when the exact quantity fits a float."""
    try:
        return float(value)
    except OverflowError:
        return None
