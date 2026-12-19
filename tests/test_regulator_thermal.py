"""Reviewed steady-state linear-regulator thermal screening."""

from fractions import Fraction

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.regulator_feedback import scan_regulator_feedback_map
from kicad_tooling.hwrepo.regulator_headroom import RegulatorHeadroomRequirement
from kicad_tooling.hwrepo.regulator_thermal import (
    RegulatorThermalRequirement,
    regulator_thermal_bounds,
)
from tests.test_regulator_feedback import regulator_feedback_map, regulator_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id="power.regulator_feedback_mismatch"),
]


def thermal(limit: float) -> RegulatorThermalRequirement:
    return RegulatorThermalRequirement(
        maximum_load_a=0.1,
        maximum_quiescent_a=0.001,
        maximum_ambient_c=40,
        maximum_theta_ja_c_per_w=50,
        maximum_junction_c=limit,
        basis="Synthetic board thermal bounds",
    )


def supply() -> RegulatorHeadroomRequirement:
    return RegulatorHeadroomRequirement(
        input_pin="U1.3",
        expected_input_pin_function="VIN",
        input_net="VIN",
        minimum_input_v=7,
        maximum_input_v=12,
        maximum_dropout_v=0.5,
        required_margin_v=0.2,
        basis="Synthetic linear regulator",
    )


def test_thermal_exact_bounds() -> None:
    power, junction = regulator_thermal_bounds(thermal(100), supply(), Fraction(5))
    assert power == Fraction("0.712")
    assert junction == Fraction("75.6")


@pytest.mark.parametrize(("limit", "status"), ((100, "COMPLETE"), (50, "OUT_OF_RANGE")))
def test_thermal_limit_and_replay(limit: float, status: str) -> None:
    mapping = regulator_feedback_map()
    item = mapping.regulators[0].model_copy(
        update={
            "headroom": supply(),
            "thermal": thermal(limit),
            "minimum_target_output_voltage_v": 4,
            "maximum_target_output_voltage_v": 7,
        }
    )
    observed = regulator_netlist()
    observed = observed.model_copy(
        update={"pin_functions": {**observed.pin_functions, "U1.3": "VIN"}}
    )
    (entry,) = scan_regulator_feedback_map(
        mapping.model_copy(update={"regulators": (item,)}), observed, "a" * 64
    ).entries
    assert entry.status == status
    assert entry.calculated_thermal_bounds is not None
    assert type(entry).model_validate_json(entry.model_dump_json()) == entry
    with pytest.raises(ValidationError, match="retained source evidence"):
        type(entry).model_validate({**entry.model_dump(), "calculated_thermal_bounds": (0, 40)})


def test_thermal_requires_supply_and_valid_temperature_bounds() -> None:
    item = regulator_feedback_map().regulators[0]
    with pytest.raises(ValidationError, match="requires reviewed input bounds"):
        type(item).model_validate({**item.model_dump(), "thermal": thermal(100)})
    with pytest.raises(ValidationError, match="ambient ceiling"):
        thermal(30)


def test_thermal_load_must_cover_reviewed_output_load() -> None:
    from tests.test_regulator_minimum_load import load_requirement

    mapping = regulator_feedback_map()
    item = mapping.regulators[0]
    item = item.model_copy(
        update={
            "upper_resistor": item.upper_resistor.model_copy(
                update={"tolerance_percent": 1, "tolerance_basis": "Synthetic upper"}
            ),
            "lower_resistor": item.lower_resistor.model_copy(
                update={"tolerance_percent": 1, "tolerance_basis": "Synthetic lower"}
            ),
            "headroom": supply(),
            "thermal": thermal(100),
            "minimum_load": load_requirement(0),
            "minimum_target_output_voltage_v": 4,
            "maximum_target_output_voltage_v": 7,
        }
    )
    observed = regulator_netlist()
    observed = observed.model_copy(
        update={"pin_functions": {**observed.pin_functions, "U1.3": "VIN"}}
    )
    (entry,) = scan_regulator_feedback_map(
        mapping.model_copy(update={"regulators": (item,)}), observed, "a" * 64
    ).entries
    assert entry.status == "INCOMPLETE"
    assert entry.calculated_output_minimum_v is None
    assert any("thermal load bound" in issue for issue in entry.issues)
    item = item.model_copy(
        update={"thermal": thermal(150).model_copy(update={"maximum_load_a": 0.2})}
    )
    (control,) = scan_regulator_feedback_map(
        mapping.model_copy(update={"regulators": (item,)}), observed, "a" * 64
    ).entries
    assert control.status == "COMPLETE"
