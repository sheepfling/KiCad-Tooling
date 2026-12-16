"""Signed feedback current bounds for explicitly mapped regulators."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.regulator_feedback_models import FeedbackInputCurrentBounds
from kicad_tooling.hwrepo.voltage_divider_math import feedback_exact_voltage_range
from tests.test_regulator_feedback import regulator_feedback_map, regulator_netlist, report

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id="power.regulator_feedback_mismatch"),
]


def test_signed_current_can_reverse_upper_resistor_corner() -> None:
    low, high = feedback_exact_voltage_range(1, 1, 1000, 1000, 10, 0, -0.002, -0.002)
    assert float(low) == pytest.approx(-0.1)
    assert float(high) == pytest.approx(0.1)


def test_current_bounds_change_setpoint_and_project_evidence() -> None:
    mapping = regulator_feedback_map()
    requirement = mapping.regulators[0].model_copy(
        update={
            "feedback_input_current": FeedbackInputCurrentBounds(
                minimum_a=0, maximum_a=1e-6, basis="Synthetic FB current limits"
            )
        }
    )
    result = report(regulator_netlist(), mapping.model_copy(update={"regulators": (requirement,)}))
    entry = result.regulator_feedback_coverage.entries[0]
    assert entry.status == "OUT_OF_RANGE"
    assert entry.calculated_output_maximum_v == pytest.approx(5.39527272727)
    finding = next(f for f in result.findings if f.rule_id == "power.regulator_feedback_mismatch")
    assert finding.evidence["feedback_input_current_basis"] == ("Synthetic FB current limits",)
    assert "calculated_output_range_v" in finding.evidence


def test_zero_current_preserves_valid_control() -> None:
    mapping = regulator_feedback_map()
    (requirement,) = mapping.regulators
    requirement = requirement.model_copy(
        update={
            "feedback_input_current": FeedbackInputCurrentBounds(
                minimum_a=0, maximum_a=0, basis="Synthetic zero current control"
            )
        }
    )
    result = report(regulator_netlist(), mapping.model_copy(update={"regulators": (requirement,)}))
    assert result.regulator_feedback_coverage.entries[0].status == "COMPLETE"


def test_nonpositive_result_is_incomplete() -> None:
    mapping = regulator_feedback_map()
    requirement = mapping.regulators[0].model_copy(
        update={
            "feedback_input_current": FeedbackInputCurrentBounds(
                minimum_a=-1, maximum_a=0, basis="Synthetic extreme current"
            )
        }
    )
    result = report(regulator_netlist(), mapping.model_copy(update={"regulators": (requirement,)}))
    assert result.regulator_feedback_coverage.entries[0].status == "INCOMPLETE"
    assert result.regulator_feedback_coverage.entries[0].calculated_output_minimum_v is None


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_current_bounds_reach_project_gates(tmp_path, gate: str) -> None:
    from tests.test_verify_regulator_feedback import _run_gate, _set_feedback_map
    from tests.verify_component_peer_gate_support import create_component_peer_lint_project

    project = create_component_peer_lint_project(tmp_path / "repository")
    mapping = regulator_feedback_map()
    (requirement,) = mapping.regulators
    requirement = requirement.model_copy(
        update={
            "feedback_input_current": FeedbackInputCurrentBounds(
                minimum_a=0, maximum_a=1e-6, basis="Synthetic FB current limits"
            )
        }
    )
    _set_feedback_map(project, mapping.model_copy(update={"regulators": (requirement,)}))
    result = _run_gate(
        project, gate=gate, observed=regulator_netlist(), output_name=f"current-{gate}"
    )
    finding = next(f for f in result.findings if f.rule_id == "power.regulator_feedback_mismatch")
    assert finding.evidence["feedback_input_current_basis"] == ("Synthetic FB current limits",)


@pytest.mark.parametrize("low,high", [(1, 0), (float("nan"), 0), (0, float("inf"))])
def test_invalid_current_bounds_are_rejected(low: float, high: float) -> None:
    with pytest.raises(ValidationError):
        FeedbackInputCurrentBounds(minimum_a=low, maximum_a=high, basis="Synthetic limits")
