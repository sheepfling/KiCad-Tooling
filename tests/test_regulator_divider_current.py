"""Reviewed regulator feedback branch current bounds."""

from decimal import Decimal
from fractions import Fraction

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.regulator_divider_current import (
    RegulatorDividerCurrentLimits,
    feedback_branch_current_ranges,
)
from kicad_tooling.hwrepo.regulator_feedback import scan_regulator_feedback_map
from tests.test_regulator_feedback import regulator_feedback_map, regulator_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id="power.regulator_feedback_mismatch"),
]


def test_branch_current_includes_signed_feedback_current() -> None:
    bounds = feedback_branch_current_ranges(1, 1, Decimal(1000), Decimal(1000), 1, 1, -0.003, 0.001)
    assert bounds == (
        Fraction(1, 1010) - Fraction("0.003"),
        Fraction(1, 990) + Fraction("0.001"),
        Fraction(1, 1010),
        Fraction(1, 990),
    )


@pytest.mark.parametrize(("upper_max", "status"), ((0.001, "COMPLETE"), (1e-6, "OUT_OF_RANGE")))
def test_branch_current_limits_replay(upper_max: float, status: str) -> None:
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
            "current_limits": RegulatorDividerCurrentLimits(
                upper_minimum_a=0,
                upper_maximum_a=upper_max,
                lower_minimum_a=1e-6,
                lower_maximum_a=1e-4,
                basis="Synthetic current limits",
            ),
            "minimum_target_output_voltage_v": 4,
            "maximum_target_output_voltage_v": 7,
        }
    )
    (entry,) = scan_regulator_feedback_map(
        mapping.model_copy(update={"regulators": (item,)}), regulator_netlist(), "a" * 64
    ).entries
    assert entry.status == status
    assert entry.calculated_branch_current_a is not None
    assert type(entry).model_validate_json(entry.model_dump_json()) == entry
    with pytest.raises(ValidationError, match="retained source evidence"):
        type(entry).model_validate(
            {**entry.model_dump(), "calculated_branch_current_a": (0, 0, 0, 0)}
        )


def test_current_limits_require_reviewed_tolerances() -> None:
    item = regulator_feedback_map().regulators[0]
    with pytest.raises(ValidationError, match="require reviewed resistor tolerances"):
        type(item).model_validate(
            {
                **item.model_dump(),
                "current_limits": {
                    "upper_minimum_a": 0,
                    "upper_maximum_a": 1,
                    "lower_minimum_a": 0.1,
                    "lower_maximum_a": 1,
                    "basis": "Synthetic",
                },
            }
        )
