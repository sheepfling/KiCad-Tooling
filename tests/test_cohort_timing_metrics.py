"""Paired review timing metrics retain missing and zero-time boundaries."""

import json

import pytest

from kicad_tooling.hwrepo.cohort_measurement_models import CohortUnit
from kicad_tooling.hwrepo.cohort_timing_metrics import paired_timing_changes

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint]


def _unit(id_: str, baseline: float | None, assisted: float | None) -> CohortUnit:
    return CohortUnit(
        id=id_,
        applicability="supported",
        baseline="quiet",
        candidate="quiet",
        baseline_minutes=baseline,
        assisted_minutes=assisted,
    )


def test_paired_timing_changes_include_slowdowns_and_missing_units() -> None:
    result = paired_timing_changes(
        (_unit("a", 10, 5), _unit("b", 4, 6), _unit("c", 2, 2), _unit("d", None, None))
    )
    assert result == {
        "paired_units": 3,
        "supported_units": 4,
        "untimed_supported_units": 1,
        "timed_supported_fraction": 0.75,
        "unresolved_prompt_units": 0,
        "faster_units": 1,
        "unchanged_units": 1,
        "slower_units": 1,
        "median_minutes_saved": 0,
        "fraction_of_baseline_time_saved": 3 / 16,
    }


def test_zero_baseline_does_not_produce_a_percentage() -> None:
    result = paired_timing_changes((_unit("a", 0, 1),))
    assert result["slower_units"] == 1
    assert result["fraction_of_baseline_time_saved"] is None
    assert paired_timing_changes(())["median_minutes_saved"] is None
    assert paired_timing_changes(())["timed_supported_fraction"] is None


def test_unresolved_prompts_are_counted_with_timing_coverage() -> None:
    prompt = _unit("a", None, None).model_copy(update={"candidate": "prompt"})
    result = paired_timing_changes((prompt,))
    assert result["unresolved_prompt_units"] == 1
    assert result["timed_supported_fraction"] == 0


def test_extreme_timing_values_remain_valid_json() -> None:
    result = paired_timing_changes((_unit("a", 1e-300, 1e300), _unit("b", 1e-300, 1e300)))
    assert result["fraction_of_baseline_time_saved"] is None
    assert result["slower_units"] == 2
    json.dumps(result, allow_nan=False)
