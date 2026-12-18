"""Reviewed shutdown ordering compares bounds from a common event."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.power_sequence_models import PowerSequenceMap
from kicad_tooling.hwrepo.power_sequence_shutdown import PowerShutdownTiming, power_shutdown_issue
from kicad_tooling.hwrepo.power_sequences import power_sequence_mismatches
from tests.power_sequence_support import (
    RULE_ID,
    lint_report,
    power_sequence_map,
    power_sequence_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(("invalid", "fails"), ((0.29, True), (0.3, False), (0.31, False)))
def test_shutdown_order_reaches_lint_at_decimal_boundary(invalid: float, fails: bool) -> None:
    data = power_sequence_map().model_dump()
    data["dependencies"][0]["shutdown_timing"] = {
        "predecessor_invalid_earliest_ms": invalid,
        "successor_safe_latest_ms": 0.2,
        "required_separation_ms": 0.1,
        "basis": "Synthetic bounds relative to common shutdown assertion",
    }
    sequence = PowerSequenceMap.model_validate(data)
    mismatches = power_sequence_mismatches(sequence, power_sequence_netlist())
    assert bool(mismatches) == fails
    findings = [
        item
        for item in lint_report(power_sequence_netlist(), sequence).findings
        if item.rule_id == RULE_ID
    ]
    assert bool(findings) == fails
    if fails:
        assert mismatches[0].stage_id == "rail-b"
        assert "successor-safe" in mismatches[0].issues[0]


def test_shutdown_rejects_inconsistent_and_nonfinite_bounds() -> None:
    values = {
        "predecessor_invalid_earliest_ms": 2,
        "successor_safe_latest_ms": 1,
        "required_separation_ms": 0,
        "basis": "Synthetic",
    }
    for changes in (
        {"predecessor_invalid_latest_ms": 1},
        {"successor_safe_latest_ms": float("inf")},
        {"required_separation_ms": -1},
    ):
        with pytest.raises(ValidationError):
            PowerShutdownTiming.model_validate(values | changes)
    assert power_shutdown_issue("dependency", PowerShutdownTiming.model_validate(values)) is None
