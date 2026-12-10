"""Tolerance-corner checks for authored adjustable-regulator dividers."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint import text_report
from kicad_tooling.hwrepo.models import RegulatorFeedbackMap
from tests.test_regulator_feedback import (
    regulator_feedback_map,
    regulator_netlist,
    report,
)

RULE_ID = "power.regulator_feedback_mismatch"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def regulator_feedback_tolerance_map(
    *,
    tolerance_percent: float = 1.0,
    minimum_target_v: float = 5.1,
    maximum_target_v: float = 5.22,
) -> RegulatorFeedbackMap:
    """Add explicit, independently bounded resistor tolerances to the synthetic map."""
    data = regulator_feedback_map().model_dump(mode="python")
    requirement = data["regulators"][0]
    requirement["minimum_target_output_voltage_v"] = minimum_target_v
    requirement["maximum_target_output_voltage_v"] = maximum_target_v
    for name in ("upper_resistor", "lower_resistor"):
        resistor = requirement[name]
        resistor["maximum_tolerance_percent"] = tolerance_percent
        resistor["tolerance_basis"] = (
            f"Synthetic resistor specification for {resistor['reference']}"
        )
    return RegulatorFeedbackMap.model_validate(data)


def regulator_feedback_temperature_map(
    *,
    maximum_tcr_ppm_per_c: float = 100.0,
    minimum_temperature_c: float = -40.0,
    maximum_temperature_c: float = 105.0,
    reference_temperature_c: float = 25.0,
    minimum_target_v: float = 5.1,
    maximum_target_v: float = 5.22,
) -> RegulatorFeedbackMap:
    """Add synthetic independent resistor TCR and component-temperature bounds."""
    data = regulator_feedback_map().model_dump(mode="python")
    requirement = data["regulators"][0]
    requirement["minimum_target_output_voltage_v"] = minimum_target_v
    requirement["maximum_target_output_voltage_v"] = maximum_target_v
    for name in ("upper_resistor", "lower_resistor"):
        resistor = requirement[name]
        resistor["temperature"] = {
            "maximum_absolute_temperature_coefficient_ppm_per_c": maximum_tcr_ppm_per_c,
            "minimum_resistor_temperature_c": minimum_temperature_c,
            "maximum_resistor_temperature_c": maximum_temperature_c,
            "reference_temperature_c": reference_temperature_c,
            "temperature_coefficient_basis": (f"Synthetic TCR limit for {resistor['reference']}"),
            "resistor_temperature_basis": (
                f"Synthetic resistor-body range for {resistor['reference']}"
            ),
        }
    return RegulatorFeedbackMap.model_validate(data)


def test_authored_resistor_corners_catch_output_failure_hidden_by_nominal_values() -> None:
    result = report(regulator_netlist(), regulator_feedback_tolerance_map())

    entry = result.regulator_feedback_coverage.entries[0]
    assert result.status == "REVIEW"
    assert entry.status == "OUT_OF_RANGE"
    assert entry.calculated_output_minimum_v == pytest.approx(5.112)
    assert entry.calculated_output_maximum_v == pytest.approx(5.215272727272727)
    assert entry.target_output_minimum_v <= entry.calculated_output_minimum_v
    assert entry.calculated_output_maximum_v <= entry.target_output_maximum_v
    assert entry.calculated_tolerance_output_minimum_v == pytest.approx(5.0264554455445545)
    assert entry.calculated_tolerance_output_maximum_v == pytest.approx(5.304308539944904)
    assert entry.maximum_tolerance_percent == {"R1": 1.0, "R2": 1.0}
    assert set(entry.tolerance_basis) == {"R1", "R2"}
    assert any("tolerance-bounded output range" in issue for issue in entry.issues)

    finding = next(item for item in result.findings if item.rule_id == RULE_ID)
    assert finding.evidence["calculated_nominal_output_range_v"] == ("5.112–5.21527 V",)
    assert finding.evidence["calculated_tolerance_output_range_v"] != ("unavailable",)
    assert finding.evidence["maximum_tolerance_percent"] == ("R1=1%", "R2=1%")
    assert "R1: Synthetic resistor specification for R1" in finding.evidence["tolerance_basis"]
    assert "Calculated tolerance-bounded output: 5.02646–5.30431 V" in text_report(result)


def test_authored_tolerance_window_is_a_valid_control_when_target_contains_corners() -> None:
    result = report(
        regulator_netlist(),
        regulator_feedback_tolerance_map(minimum_target_v=5.0, maximum_target_v=5.35),
    )

    entry = result.regulator_feedback_coverage.entries[0]
    assert result.status == "PASS"
    assert entry.status == "COMPLETE"
    assert entry.target_output_minimum_v <= entry.calculated_tolerance_output_minimum_v
    assert entry.calculated_tolerance_output_maximum_v <= entry.target_output_maximum_v
    assert not any(item.rule_id == RULE_ID for item in result.findings)


def test_reduced_tolerance_clears_only_the_tolerance_overrange() -> None:
    original = report(regulator_netlist(), regulator_feedback_tolerance_map())
    tightened = report(
        regulator_netlist(),
        regulator_feedback_tolerance_map(tolerance_percent=0.05),
    )

    original_entry = original.regulator_feedback_coverage.entries[0]
    tightened_entry = tightened.regulator_feedback_coverage.entries[0]
    assert original_entry.status == "OUT_OF_RANGE"
    assert tightened_entry.status == "COMPLETE"
    assert tightened_entry.calculated_output_minimum_v == original_entry.calculated_output_minimum_v
    assert tightened_entry.calculated_output_maximum_v == original_entry.calculated_output_maximum_v
    assert (
        original_entry.calculated_tolerance_output_minimum_v
        < tightened_entry.calculated_tolerance_output_minimum_v
    )
    assert (
        tightened_entry.calculated_tolerance_output_maximum_v
        < original_entry.calculated_tolerance_output_maximum_v
    )


@pytest.mark.parametrize(
    ("tolerance_percent", "tolerance_basis"),
    ((1.0, None), (None, "Synthetic datasheet citation"), (100.0, "Synthetic datasheet")),
)
def test_each_resistor_requires_a_valid_cited_tolerance_bound(
    tolerance_percent: float | None,
    tolerance_basis: str | None,
) -> None:
    data = regulator_feedback_map().model_dump(mode="python")
    data["regulators"][0]["upper_resistor"]["maximum_tolerance_percent"] = tolerance_percent
    data["regulators"][0]["upper_resistor"]["tolerance_basis"] = tolerance_basis

    with pytest.raises(ValidationError):
        RegulatorFeedbackMap.model_validate(data)


def test_both_resistor_tolerance_bounds_must_be_supplied_together() -> None:
    data = regulator_feedback_map().model_dump(mode="python")
    upper = data["regulators"][0]["upper_resistor"]
    upper["maximum_tolerance_percent"] = 1.0
    upper["tolerance_basis"] = "Synthetic resistor specification"

    with pytest.raises(ValidationError, match="Both regulator divider resistor tolerance"):
        RegulatorFeedbackMap.model_validate(data)


def test_unmapped_tolerance_preserves_the_existing_nominal_only_result() -> None:
    entry = report(
        regulator_netlist(), regulator_feedback_map()
    ).regulator_feedback_coverage.entries[0]

    assert entry.status == "COMPLETE"
    assert entry.maximum_tolerance_percent == {}
    assert entry.tolerance_basis == {}
    assert entry.calculated_tolerance_output_minimum_v is None
    assert entry.calculated_tolerance_output_maximum_v is None


def test_authored_temperature_corners_catch_output_failure_hidden_by_nominal_values() -> None:
    result = report(regulator_netlist(), regulator_feedback_temperature_map())

    entry = result.regulator_feedback_coverage.entries[0]
    assert result.status == "REVIEW"
    assert entry.status == "OUT_OF_RANGE"
    assert entry.calculated_output_minimum_v == pytest.approx(5.112)
    assert entry.calculated_output_maximum_v == pytest.approx(5.215272727272727)
    assert entry.target_output_minimum_v <= entry.calculated_output_minimum_v
    assert entry.calculated_output_maximum_v <= entry.target_output_maximum_v
    assert entry.calculated_temperature_corner_output_minimum_v == pytest.approx(5.043428571428572)
    assert entry.calculated_temperature_corner_output_maximum_v == pytest.approx(5.286357771260997)
    assert set(entry.resistor_temperature_requirements) == {"R1", "R2"}

    finding = next(item for item in result.findings if item.rule_id == RULE_ID)
    assert finding.evidence["calculated_nominal_output_range_v"] == ("5.112–5.21527 V",)
    assert finding.evidence["calculated_temperature_corner_output_range_v"] != ("unavailable",)
    assert any(
        item.startswith("R1: max |TCR|=100 ppm/°C")
        for item in finding.evidence["resistor_temperature_requirements"]
    )
    assert "Calculated resistor operating-corner output" in text_report(result)


def test_tcr_temperature_valid_control_and_zero_tcr_boundary() -> None:
    wide_target = report(
        regulator_netlist(),
        regulator_feedback_temperature_map(minimum_target_v=5.0, maximum_target_v=5.35),
    )
    assert wide_target.status == "PASS"
    assert not any(item.rule_id == RULE_ID for item in wide_target.findings)

    nominal = report(regulator_netlist(), regulator_feedback_map())
    nominal_entry = nominal.regulator_feedback_coverage.entries[0]
    assert nominal_entry.calculated_output_minimum_v is not None
    assert nominal_entry.calculated_output_maximum_v is not None
    zero_tcr_boundary = report(
        regulator_netlist(),
        regulator_feedback_temperature_map(
            maximum_tcr_ppm_per_c=0.0,
            minimum_temperature_c=-40.0,
            maximum_temperature_c=105.0,
            minimum_target_v=nominal_entry.calculated_output_minimum_v,
            maximum_target_v=nominal_entry.calculated_output_maximum_v,
        ),
    )
    boundary = zero_tcr_boundary.regulator_feedback_coverage.entries[0]
    assert boundary.status == "COMPLETE"
    assert (
        boundary.calculated_temperature_corner_output_minimum_v == boundary.target_output_minimum_v
    )
    assert (
        boundary.calculated_temperature_corner_output_maximum_v == boundary.target_output_maximum_v
    )


def test_narrower_resistor_temperature_window_narrows_the_output_range() -> None:
    wide = report(regulator_netlist(), regulator_feedback_temperature_map())
    narrow = report(
        regulator_netlist(),
        regulator_feedback_temperature_map(
            minimum_temperature_c=20.0,
            maximum_temperature_c=30.0,
            minimum_target_v=5.0,
            maximum_target_v=5.35,
        ),
    )

    wide_entry = wide.regulator_feedback_coverage.entries[0]
    narrow_entry = narrow.regulator_feedback_coverage.entries[0]
    assert narrow_entry.calculated_temperature_corner_output_minimum_v > (
        wide_entry.calculated_temperature_corner_output_minimum_v
    )
    assert narrow_entry.calculated_temperature_corner_output_maximum_v < (
        wide_entry.calculated_temperature_corner_output_maximum_v
    )


def test_temperature_requirement_rejects_incomplete_or_nonpositive_resistor_bounds() -> None:
    data = regulator_feedback_map().model_dump(mode="python")
    resistor = data["regulators"][0]["upper_resistor"]
    resistor["temperature"] = {
        "maximum_absolute_temperature_coefficient_ppm_per_c": 100.0,
        "minimum_resistor_temperature_c": -40.0,
        "maximum_resistor_temperature_c": 105.0,
        "reference_temperature_c": 25.0,
        "temperature_coefficient_basis": "Synthetic TCR source",
        "resistor_temperature_basis": "Synthetic thermal envelope",
    }
    with pytest.raises(ValidationError, match="Both regulator divider resistor temperature"):
        RegulatorFeedbackMap.model_validate(data)

    for lower, upper, tcr in ((105.0, -40.0, 100.0), (-40.0, 105.0, 1_000_000.0)):
        invalid = regulator_feedback_map().model_dump(mode="python")
        for name in ("upper_resistor", "lower_resistor"):
            invalid_resistor = invalid["regulators"][0][name]
            invalid_resistor["temperature"] = {
                "maximum_absolute_temperature_coefficient_ppm_per_c": tcr,
                "minimum_resistor_temperature_c": lower,
                "maximum_resistor_temperature_c": upper,
                "reference_temperature_c": 25.0,
                "temperature_coefficient_basis": "Synthetic TCR source",
                "resistor_temperature_basis": "Synthetic thermal envelope",
            }
        with pytest.raises(ValidationError):
            RegulatorFeedbackMap.model_validate(invalid)


def test_incomplete_netlist_preserves_temperature_requirements_without_corner_result() -> None:
    data = regulator_feedback_temperature_map().model_dump(mode="python")
    data["regulators"][0]["expected_regulator_value"] = "SYNTH-MISSING"
    incomplete_map = RegulatorFeedbackMap.model_validate(data)
    result = report(regulator_netlist(), incomplete_map)

    entry = result.regulator_feedback_coverage.entries[0]
    assert entry.status == "INCOMPLETE"
    assert set(entry.resistor_temperature_requirements) == {"R1", "R2"}
    assert entry.calculated_temperature_corner_output_minimum_v is None
    assert entry.calculated_temperature_corner_output_maximum_v is None
