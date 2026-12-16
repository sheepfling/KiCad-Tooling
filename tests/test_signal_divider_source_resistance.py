"""Thevenin source resistance in mapped signal dividers."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint import evaluate, text_report
from kicad_tooling.hwrepo.models import ContractCoachReport, DesignLintPolicy
from kicad_tooling.hwrepo.signal_divider_models import (
    SignalDividerInputCurrent,
    SignalDividerSourceResistance,
)
from kicad_tooling.hwrepo.voltage_divider_math import loaded_divider_exact_range
from tests.design_lint_fixtures.signal_divider import signal_divider_map, signal_divider_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint]
RULE_ID = "interface.signal_divider_input_range_mismatch"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(("maximum", "status"), ((1000, "COMPLETE"), (30000, "OUT_OF_RANGE")))
def test_source_resistance_changes_the_reviewed_voltage(maximum: float, status: str) -> None:
    mapping = signal_divider_map(tolerance_percents=(1, 2))
    (divider,) = mapping.dividers
    divider = divider.model_copy(
        update={
            "source_resistance": SignalDividerSourceResistance(
                minimum_ohms=0, maximum_ohms=maximum, basis="Synthetic source impedance"
            )
        }
    )
    report = evaluate(
        "synthetic-source",
        ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id="synthetic-source",
            observed=signal_divider_netlist(),
            netlist_sha256="a" * 64,
        ),
        DesignLintPolicy(signal_divider_map=mapping.model_copy(update={"dividers": (divider,)})),
    )
    entry = report.signal_divider_coverage.entries[0]
    assert entry.status == status
    assert entry.calculated_loaded_input_minimum_v is not None
    assert entry.calculated_loaded_input_maximum_v is not None
    assert entry.source_resistance is not None
    assert "Synthetic source impedance" in text_report(report)
    findings = [finding for finding in report.findings if finding.rule_id == RULE_ID]
    assert bool(findings) == (status == "OUT_OF_RANGE")
    if findings:
        assert findings[0].evidence["source_resistance_basis"] == ("Synthetic source impedance",)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_source_and_signed_current_corners_include_series_resistance() -> None:
    low, high = loaded_divider_exact_range(10, 10, 1000, 1000, 0, 0, -0.001, 0.001, 0, 1000)
    assert float(low) == pytest.approx(8 / 3)
    assert float(high) == pytest.approx(5.5)
    assert SignalDividerInputCurrent(minimum_a=-0.001, maximum_a=0.001, basis="test")


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(("minimum", "maximum"), ((-1, 2), (2, 1)))
def test_invalid_source_resistance_is_rejected(minimum: float, maximum: float) -> None:
    with pytest.raises(ValidationError):
        SignalDividerSourceResistance(
            minimum_ohms=minimum, maximum_ohms=maximum, basis="Synthetic source impedance"
        )
