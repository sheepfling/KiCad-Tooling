"""Reviewed regulator feedback resistor dissipation checks."""

from fractions import Fraction

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.models import ContractCoachReport, DesignLintPolicy
from kicad_tooling.hwrepo.regulator_divider_power import (
    RegulatorDividerPowerLimits,
    feedback_resistor_power_maxima,
)
from kicad_tooling.hwrepo.regulator_feedback import scan_regulator_feedback_map
from tests.test_regulator_feedback import regulator_feedback_map, regulator_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id="power.regulator_feedback_mismatch"),
]


def test_feedback_power_bounds_include_signed_current_extremes() -> None:
    upper, lower = feedback_resistor_power_maxima(
        0.9, 1, Fraction(1000), Fraction(1000), 0, 0, -0.003, 0
    )
    assert upper == Fraction("0.0021") ** 2 * 1000
    assert lower == Fraction(1, 1000)


@pytest.mark.parametrize(("allowance", "status"), ((1, "COMPLETE"), (1e-6, "OUT_OF_RANGE")))
def test_feedback_resistor_power_limits(allowance: float, status: str) -> None:
    mapping = regulator_feedback_map()
    (item,) = mapping.regulators
    upper = item.upper_resistor.model_copy(
        update={"tolerance_percent": 1, "tolerance_basis": "Synthetic tolerance"}
    )
    lower = item.lower_resistor.model_copy(
        update={"tolerance_percent": 1, "tolerance_basis": "Synthetic tolerance"}
    )
    limit = RegulatorDividerPowerLimits(
        upper_allowable_w=allowance,
        lower_allowable_w=allowance,
        maximum_utilization_fraction=0.8,
        basis="Synthetic derating",
    )
    item = item.model_copy(
        update={
            "upper_resistor": upper,
            "lower_resistor": lower,
            "power_limits": limit,
            "minimum_target_output_voltage_v": 4,
            "maximum_target_output_voltage_v": 7,
        }
    )
    mapping = mapping.model_copy(update={"regulators": (item,)})
    observed = regulator_netlist()
    (entry,) = scan_regulator_feedback_map(mapping, observed, "a" * 64).entries
    assert entry.status == status
    assert entry.calculated_upper_power_maximum_w is not None
    assert entry.calculated_lower_power_maximum_w == pytest.approx(0.808**2 / (33000 * 0.99))
    result = evaluate(
        "synthetic",
        ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id="synthetic",
            observed=observed,
            netlist_sha256="a" * 64,
        ),
        DesignLintPolicy(regulator_feedback_map=mapping),
    )
    if status == "OUT_OF_RANGE":
        finding = next(
            f for f in result.findings if f.rule_id == "power.regulator_feedback_mismatch"
        )
        assert finding.evidence["power_basis"] == ("Synthetic derating",)


def test_power_limits_require_tolerances() -> None:
    item = regulator_feedback_map().regulators[0]
    payload = item.model_dump()
    payload["power_limits"] = {
        "upper_allowable_w": 0.1,
        "lower_allowable_w": 0.1,
        "maximum_utilization_fraction": 0.8,
        "basis": "Synthetic",
    }
    with pytest.raises(ValidationError, match="require reviewed resistor tolerances"):
        type(item).model_validate(payload)


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_feedback_power_reaches_project_gates(tmp_path, gate: str) -> None:
    from tests.test_verify_regulator_feedback import _run_gate, _set_feedback_map
    from tests.verify_component_peer_gate_support import create_component_peer_lint_project

    project = create_component_peer_lint_project(tmp_path / "repository")
    mapping = regulator_feedback_map()
    (item,) = mapping.regulators
    item = item.model_copy(
        update={
            "upper_resistor": item.upper_resistor.model_copy(
                update={"tolerance_percent": 1, "tolerance_basis": "Synthetic upper"}
            ),
            "lower_resistor": item.lower_resistor.model_copy(
                update={"tolerance_percent": 1, "tolerance_basis": "Synthetic lower"}
            ),
            "power_limits": RegulatorDividerPowerLimits(
                upper_allowable_w=1e-6,
                lower_allowable_w=1e-6,
                maximum_utilization_fraction=0.8,
                basis="Synthetic power limit",
            ),
        }
    )
    _set_feedback_map(project, mapping.model_copy(update={"regulators": (item,)}))
    result = _run_gate(
        project, gate=gate, observed=regulator_netlist(), output_name=f"power-{gate}"
    )
    finding = next(f for f in result.findings if f.rule_id == "power.regulator_feedback_mismatch")
    assert finding.evidence["power_basis"] == ("Synthetic power limit",)
    assert result.regulator_feedback_coverage.netlist_sha256 == result.netlist_sha256
