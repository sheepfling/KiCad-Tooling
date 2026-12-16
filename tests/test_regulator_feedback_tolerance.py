"""Verify authored regulator resistor tolerance bounds."""

import pytest

from kicad_tooling.hwrepo.voltage_divider_math import feedback_tolerance_voltage_range
from tests.test_regulator_feedback import regulator_feedback_map, regulator_netlist, report

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


@pytest.mark.design_lint_rule(rule_id="power.regulator_feedback_mismatch")
def test_feedback_tolerance_expands_nominal_output() -> None:
    low, high = feedback_tolerance_voltage_range(0.8, 0.8, 18000, 3300, 1, 2)
    nominal = 0.8 * (1 + 18000 / 3300)
    assert low < nominal < high
    assert low == pytest.approx(0.8 * (1 + 18000 * 0.99 / (3300 * 1.02)))
    assert high == pytest.approx(0.8 * (1 + 18000 * 1.01 / (3300 * 0.98)))


@pytest.mark.design_lint_rule(rule_id="power.regulator_feedback_mismatch")
def test_authored_tolerance_reaches_finding_evidence() -> None:
    mapping = regulator_feedback_map()
    (requirement,) = mapping.regulators
    upper = requirement.upper_resistor.model_copy(
        update={"tolerance_percent": 1.0, "tolerance_basis": "Synthetic upper tolerance"}
    )
    lower = requirement.lower_resistor.model_copy(
        update={"tolerance_percent": 1.0, "tolerance_basis": "Synthetic lower tolerance"}
    )
    mapping = mapping.model_copy(
        update={
            "regulators": (
                requirement.model_copy(update={"upper_resistor": upper, "lower_resistor": lower}),
            )
        }
    )
    result = report(regulator_netlist(), mapping)
    finding = next(f for f in result.findings if f.rule_id == "power.regulator_feedback_mismatch")
    assert finding.evidence["resistor_tolerance_percent"] == ("R1=1%", "R2=1%")
    assert "calculated_tolerance_output_range_v" in finding.evidence
