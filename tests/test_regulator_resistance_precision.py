"""Check exact resistor values in mapped regulator feedback."""

import pytest

from kicad_tooling.hwrepo.regulator_feedback import scan_regulator_feedback_map
from tests.test_regulator_feedback import regulator_feedback_map, regulator_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id="power.regulator_feedback_mismatch"),
]


@pytest.mark.parametrize(
    ("value", "status"), (("180k", "COMPLETE"), ("180.00000000000000001k", "OUT_OF_RANGE"))
)
def test_feedback_output_uses_exact_resistance(value: str, status: str) -> None:
    mapping = regulator_feedback_map()
    (item,) = mapping.regulators
    item = item.model_copy(
        update={
            "upper_resistor": item.upper_resistor.model_copy(
                update={
                    "minimum_nominal_resistance_ohms": 180000,
                    "maximum_nominal_resistance_ohms": 180000,
                }
            )
        }
    )
    observed = regulator_netlist()
    observed = observed.model_copy(
        update={
            "components": {
                **observed.components,
                "R1": observed.components["R1"].model_copy(update={"value": value}),
            }
        }
    )
    (entry,) = scan_regulator_feedback_map(
        mapping.model_copy(update={"regulators": (item,)}), observed, "a" * 64
    ).entries
    assert entry.status == status


@pytest.mark.parametrize(
    ("value", "status"), (("165k", "COMPLETE"), ("165.00000000000000001k", "OUT_OF_RANGE"))
)
def test_feedback_voltage_uses_exact_resistance(value: str, status: str) -> None:
    mapping = regulator_feedback_map()
    (item,) = mapping.regulators
    item = item.model_copy(
        update={
            "minimum_feedback_reference_voltage_v": 1,
            "maximum_feedback_reference_voltage_v": 1,
            "minimum_target_output_voltage_v": 6,
            "maximum_target_output_voltage_v": 6,
            "upper_resistor": item.upper_resistor.model_copy(
                update={
                    "minimum_nominal_resistance_ohms": 160000,
                    "maximum_nominal_resistance_ohms": 190000,
                }
            ),
        }
    )
    observed = regulator_netlist()
    observed = observed.model_copy(
        update={
            "components": {
                **observed.components,
                "R1": observed.components["R1"].model_copy(update={"value": value}),
            }
        }
    )
    (entry,) = scan_regulator_feedback_map(
        mapping.model_copy(update={"regulators": (item,)}), observed, "a" * 64
    ).entries
    assert entry.status == status
