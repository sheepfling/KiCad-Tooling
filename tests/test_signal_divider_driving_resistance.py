"""Reviewed driving resistance limits for mapped signal dividers."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint import evaluate, text_report
from kicad_tooling.hwrepo.models import ContractCoachReport, DesignLintPolicy
from kicad_tooling.hwrepo.signal_divider_models import (
    SignalDividerDrivingResistance,
    SignalDividerRequirement,
    SignalDividerSourceResistance,
)
from kicad_tooling.hwrepo.voltage_divider_math import divider_maximum_driving_resistance
from tests.design_lint_fixtures.signal_divider import signal_divider_map, signal_divider_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint]
RULE_ID = "interface.signal_divider_input_range_mismatch"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(("limit", "status"), ((30000, "COMPLETE"), (28000, "OUT_OF_RANGE")))
def test_driving_limit_uses_worst_case_thevenin_resistance(limit: float, status: str) -> None:
    mapping = signal_divider_map(tolerance_percents=(1, 2))
    (divider,) = mapping.dividers
    divider = divider.model_copy(
        update={
            "source_resistance": SignalDividerSourceResistance(
                minimum_ohms=0, maximum_ohms=1000, basis="Synthetic source"
            ),
            "driving_resistance": SignalDividerDrivingResistance(
                maximum_ohms=limit, basis="Synthetic receiver limit"
            ),
        }
    )
    report = evaluate(
        "synthetic-driving",
        ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id="synthetic-driving",
            observed=signal_divider_netlist(),
            netlist_sha256="a" * 64,
        ),
        DesignLintPolicy(signal_divider_map=mapping.model_copy(update={"dividers": (divider,)})),
    )
    entry = report.signal_divider_coverage.entries[0]
    assert entry.status == status
    expected = (223200 * 33660) / (223200 + 33660)
    assert entry.calculated_driving_resistance_maximum_ohms == pytest.approx(expected)
    assert "Synthetic receiver limit" in text_report(report)
    findings = [item for item in report.findings if item.rule_id == RULE_ID]
    assert bool(findings) == (status == "OUT_OF_RANGE")
    if findings:
        assert findings[0].evidence["driving_resistance_basis"] == ("Synthetic receiver limit",)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_driving_limit_requires_explicit_source_and_valid_bounds() -> None:
    (divider,) = signal_divider_map().dividers
    data = divider.model_dump()
    data["driving_resistance"] = {"maximum_ohms": 1000, "basis": "Synthetic limit"}
    with pytest.raises(ValidationError):
        SignalDividerRequirement.model_validate(data)
    with pytest.raises(ValueError):
        divider_maximum_driving_resistance(1000, 1000, 0, 0, -1)
    assert divider_maximum_driving_resistance(1000, 1000, 0, 0, 0) == 500
