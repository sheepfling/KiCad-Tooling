"""Reviewed startup timing bounds for mapped power sequences."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.power_sequence_models import PowerSequenceMap
from kicad_tooling.hwrepo.power_sequences import power_sequence_mismatches
from tests.power_sequence_support import (
    RULE_ID,
    lint_report,
    power_sequence_map,
    power_sequence_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


def _timed_map(earliest: float) -> PowerSequenceMap:
    data = power_sequence_map().model_dump()
    data["stages"][0]["timing"] = {
        "output_valid_latest_ms": 0.3,
        "power_good_earliest_ms": earliest,
        "basis": "Synthetic worst-case startup table",
    }
    data["dependencies"][0]["timing"] = {
        "propagation_minimum_ms": 0.1,
        "required_separation_ms": 0.1,
        "basis": "Synthetic enable separation requirement",
    }
    return PowerSequenceMap.model_validate(data)


@pytest.mark.parametrize(("earliest", "fails"), ((0.3, False), (0.4, False), (0.29, True)))
def test_reviewed_timing_bounds_and_decimal_boundary(earliest: float, fails: bool) -> None:
    sequence = _timed_map(earliest)
    observed = power_sequence_netlist()
    mismatches = power_sequence_mismatches(sequence, observed)
    assert bool(mismatches) == fails
    report = lint_report(observed, sequence)
    findings = [item for item in report.findings if item.rule_id == RULE_ID]
    assert bool(findings) == fails
    if fails:
        assert mismatches[0].stage_id == "rail-b"
        assert "Synthetic worst-case startup table" in mismatches[0].issues[0]
        assert findings[0].evidence["issues"] == mismatches[0].issues


def test_timing_requires_predecessor_bounds_and_power_good() -> None:
    data = _timed_map(0.3).model_dump()
    data["stages"][0]["timing"] = None
    with pytest.raises(ValidationError, match="require predecessor timing bounds"):
        PowerSequenceMap.model_validate(data)
    data = _timed_map(0.3).model_dump()
    data["stages"][0]["power_good"] = None
    with pytest.raises(ValidationError, match="requires a mapped power-good"):
        PowerSequenceMap.model_validate(data)


@pytest.mark.parametrize("invalid", (-1, float("inf"), float("nan")))
def test_invalid_timing_bounds_are_rejected(invalid: float) -> None:
    data = _timed_map(0.3).model_dump()
    data["stages"][0]["timing"]["output_valid_latest_ms"] = invalid
    with pytest.raises(ValidationError):
        PowerSequenceMap.model_validate(data)
