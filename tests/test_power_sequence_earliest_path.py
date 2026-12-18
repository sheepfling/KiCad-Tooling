"""Minimum final-enable timing on a reviewed serial path."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.power_sequence_models import PowerSequenceMap
from kicad_tooling.hwrepo.power_sequence_paths import power_sequence_path_issues
from kicad_tooling.hwrepo.power_sequences import power_sequence_mismatches
from tests.power_sequence_path_support import path_deadline_data, path_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(("minimum", "fails"), ((0.69, False), (0.7, False), (0.71, True)))
def test_earliest_enable_uses_minimum_delays(minimum: float, fails: bool) -> None:
    data = path_deadline_data()
    data["path_deadlines"][0]["earliest_enable_ms"] = minimum
    sequence = PowerSequenceMap.model_validate(data)
    assert bool(power_sequence_path_issues(sequence)) == fails
    mismatches = power_sequence_mismatches(sequence, path_netlist())
    assert bool(mismatches) == fails
    if fails:
        assert mismatches[0].stage_id == "rail-c"
        assert "earliest final enable" in mismatches[0].issues[0]


def test_earliest_enable_cannot_exceed_latest_deadline() -> None:
    data = path_deadline_data()
    data["path_deadlines"][0]["earliest_enable_ms"] = 1.8
    with pytest.raises(ValidationError, match="Earliest path enable"):
        PowerSequenceMap.model_validate(data)


@pytest.mark.parametrize(("minimum", "fails"), ((0.79, False), (0.8, False), (0.81, True)))
def test_earliest_output_includes_minimum_settling(minimum: float, fails: bool) -> None:
    data = path_deadline_data()
    data["path_deadlines"][0].update(
        final_output_valid_min_after_enable_ms=0.1,
        earliest_output_valid_ms=minimum,
        earliest_output_valid_basis="Synthetic minimum settling",
    )
    sequence = PowerSequenceMap.model_validate(data)
    mismatches = power_sequence_mismatches(sequence, path_netlist())
    assert bool(mismatches) == fails
    if fails:
        assert mismatches[0].stage_id == "rail-c"
        assert "earliest output valid" in mismatches[0].issues[0]


def test_minimum_settling_requires_complete_consistent_bounds() -> None:
    for fields in (
        {"earliest_output_valid_ms": 1},
        {
            "final_output_valid_min_after_enable_ms": 0.4,
            "earliest_output_valid_ms": 1,
            "earliest_output_valid_basis": "Synthetic",
            "final_output_valid_max_after_enable_ms": 0.3,
            "output_valid_deadline_ms": 2,
            "output_valid_basis": "Synthetic",
        },
        {
            "final_output_valid_min_after_enable_ms": 0.1,
            "earliest_output_valid_ms": 3,
            "earliest_output_valid_basis": "Synthetic",
            "final_output_valid_max_after_enable_ms": 0.3,
            "output_valid_deadline_ms": 2,
            "output_valid_basis": "Synthetic",
        },
    ):
        data = path_deadline_data()
        data["path_deadlines"][0].update(fields)
        with pytest.raises(ValidationError):
            PowerSequenceMap.model_validate(data)
