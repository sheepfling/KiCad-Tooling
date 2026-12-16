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


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.design_lint_rule(rule_id="power.regulator_feedback_mismatch")
def test_tolerance_reaches_project_gates(tmp_path, gate: str) -> None:
    from tests.test_verify_regulator_feedback import _run_gate, _set_feedback_map
    from tests.verify_component_peer_gate_support import create_component_peer_lint_project

    project = create_component_peer_lint_project(tmp_path / "repository")
    mapping = regulator_feedback_map()
    (requirement,) = mapping.regulators
    mapping = mapping.model_copy(
        update={
            "regulators": (
                requirement.model_copy(
                    update={
                        "upper_resistor": requirement.upper_resistor.model_copy(
                            update={"tolerance_percent": 1.0, "tolerance_basis": "Synthetic upper"}
                        ),
                        "lower_resistor": requirement.lower_resistor.model_copy(
                            update={"tolerance_percent": 1.0, "tolerance_basis": "Synthetic lower"}
                        ),
                    }
                ),
            )
        }
    )
    _set_feedback_map(project, mapping)
    result = _run_gate(
        project, gate=gate, observed=regulator_netlist(), output_name=f"tolerance-{gate}"
    )
    finding = next(f for f in result.findings if f.rule_id == "power.regulator_feedback_mismatch")
    assert finding.evidence["resistor_tolerance_percent"] == ("R1=1%", "R2=1%")


@pytest.mark.design_lint_rule(rule_id="power.regulator_feedback_mismatch")
@pytest.mark.parametrize(
    "target,expected", ((5.325, "COMPLETE"), (5.324999999999999, "OUT_OF_RANGE"))
)
def test_feedback_exact_output_boundary(target: float, expected: str) -> None:
    mapping = regulator_feedback_map()
    (requirement,) = mapping.regulators
    requirement = requirement.model_copy(
        update={
            "minimum_feedback_reference_voltage_v": 0.825,
            "maximum_feedback_reference_voltage_v": 0.825,
            "minimum_target_output_voltage_v": 5.0,
            "maximum_target_output_voltage_v": target,
        }
    )
    result = report(regulator_netlist(), mapping.model_copy(update={"regulators": (requirement,)}))
    assert result.regulator_feedback_coverage.entries[0].status == expected
