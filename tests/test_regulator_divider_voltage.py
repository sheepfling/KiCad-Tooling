"""Working-voltage checks for mapped regulator feedback resistors."""

from decimal import Decimal

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.regulator_divider_voltage import (
    RegulatorDividerVoltageLimits,
    feedback_resistor_voltage_maxima,
)
from kicad_tooling.hwrepo.regulator_feedback import scan_regulator_feedback_map
from tests.test_regulator_feedback import regulator_feedback_map, regulator_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id="power.regulator_feedback_mismatch"),
]


def test_voltage_bounds_include_negative_feedback_current() -> None:
    upper, lower = feedback_resistor_voltage_maxima(
        1, 1, Decimal(1000), Decimal(1000), 0, 0, -0.003, 0
    )
    assert upper == 2
    assert lower == 1


@pytest.mark.parametrize(("allowance", "status"), ((10, "COMPLETE"), (1, "OUT_OF_RANGE")))
def test_voltage_limit_and_replay(allowance: float, status: str) -> None:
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
            "voltage_limits": RegulatorDividerVoltageLimits(
                upper_allowable_v=allowance,
                lower_allowable_v=allowance,
                maximum_utilization_fraction=0.8,
                basis="Synthetic voltage limits",
            ),
            "minimum_target_output_voltage_v": 4,
            "maximum_target_output_voltage_v": 7,
        }
    )
    (entry,) = scan_regulator_feedback_map(
        mapping.model_copy(update={"regulators": (item,)}), regulator_netlist(), "a" * 64
    ).entries
    assert entry.status == status
    assert entry.calculated_lower_voltage_maximum_v == item.maximum_feedback_reference_voltage_v
    assert type(entry).model_validate_json(entry.model_dump_json()) == entry
    with pytest.raises(ValidationError, match="retained source evidence"):
        type(entry).model_validate(
            {**entry.model_dump(), "calculated_upper_voltage_maximum_v": 0.1}
        )


def test_voltage_limits_require_reviewed_tolerances() -> None:
    item = regulator_feedback_map().regulators[0]
    with pytest.raises(ValidationError, match="require reviewed resistor tolerances"):
        type(item).model_validate(
            {
                **item.model_dump(),
                "voltage_limits": {
                    "upper_allowable_v": 10,
                    "lower_allowable_v": 10,
                    "maximum_utilization_fraction": 0.8,
                    "basis": "Synthetic limits",
                },
            }
        )
