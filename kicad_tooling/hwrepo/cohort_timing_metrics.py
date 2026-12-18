"""Paired review-time changes for supported cohort units."""

from fractions import Fraction
from statistics import median

from .cohort_measurement_models import CohortUnit


def _report_timing(value: Fraction) -> float | None:
    try:
        result = float(value)
        return None if result == 0 and value else result
    except OverflowError:
        return None


def paired_timing_changes(units: tuple[CohortUnit, ...]) -> dict[str, object]:
    """Report paired savings without treating missing times as zero."""
    pairs = tuple(
        (Fraction(str(unit.baseline_minutes)), Fraction(str(unit.assisted_minutes)))
        for unit in units
        if unit.applicability == "supported"
        and unit.baseline_minutes is not None
        and unit.assisted_minutes is not None
    )
    savings = tuple(baseline - assisted for baseline, assisted in pairs)
    baseline_total = sum(baseline for baseline, _ in pairs)
    supported = tuple(unit for unit in units if unit.applicability == "supported")
    return {
        "paired_units": len(pairs),
        "supported_units": len(supported),
        "untimed_supported_units": len(supported) - len(pairs),
        "timed_supported_fraction": len(pairs) / len(supported) if supported else None,
        "unresolved_prompt_units": sum(
            unit.candidate == "prompt" and unit.disposition in {None, "unresolved"}
            for unit in supported
        ),
        "faster_units": sum(value > 0 for value in savings),
        "unchanged_units": sum(value == 0 for value in savings),
        "slower_units": sum(value < 0 for value in savings),
        "median_minutes_saved": _report_timing(median(savings)) if savings else None,
        "fraction_of_baseline_time_saved": _report_timing(
            sum(savings, Fraction(0)) / baseline_total
        )
        if baseline_total
        else None,
    }
