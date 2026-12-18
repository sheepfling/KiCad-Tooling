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


def startup_excess_endpoints(rail: PowerRail) -> dict[Fraction, Fraction]:
    """Group positive simultaneous startup excess by its ending time."""
    ending: dict[Fraction, Fraction] = {}
    for load in rail.loads:
        excess = Fraction(str(load.startup_a)) - Fraction(str(load.steady_a))
        if excess > 0 and load.startup_s > 0:
            end = Fraction(str(load.startup_s))
            ending[end] = ending.get(end, Fraction(0)) + excess
    return ending


def startup_overload_duration(rail: PowerRail) -> Fraction | None:
    """Return the time until simultaneous startup demand falls to the limit.

    Each load contributes its steady demand throughout and any positive
    startup excess until its declared duration. None represents an unbounded
    steady overload.
    """
    steady, _ = power_current_totals(rail)
    limit = Fraction(str(rail.continuous_limit_a))
    if steady > limit:
        return None
    excess_by_duration = startup_excess_endpoints(rail)
    active = steady
    for endpoint in sorted(excess_by_duration, reverse=True):
        active += excess_by_duration[endpoint]
        if active > limit:
            return endpoint
    return Fraction(0)


def finite_power_measure(value: Fraction) -> float | None:
    """Return a finite report value when the exact quantity fits a float."""
    try:
        measured = float(value)
        return None if measured == 0 and value != 0 else measured
    except OverflowError:
        return None
