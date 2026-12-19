"""Reviewed minimum regulator output-load bounds."""

from decimal import Decimal
from fractions import Fraction

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.regulator_feedback import scan_regulator_feedback_map
from kicad_tooling.hwrepo.regulator_minimum_load import (
    RegulatorMinimumLoadRequirement,
    regulator_output_load_bounds,
)
from tests.test_regulator_feedback import regulator_feedback_map, regulator_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id="power.regulator_feedback_mismatch"),
]


def load_requirement(required: float) -> RegulatorMinimumLoadRequirement:
    return RegulatorMinimumLoadRequirement(
        minimum_external_load_a=0,
        maximum_external_load_a=0.1,
        required_minimum_output_load_a=required,
        basis="Synthetic minimum load",
    )


def test_load_bounds_include_signed_feedback_current() -> None:
    low, high = regulator_output_load_bounds(
        load_requirement(0.001), 1, 1, Decimal(1000), Decimal(1000), 0, 0, -0.0001, 0.0002
    )
    assert low == Fraction("0.0009")
    assert high == Fraction("0.1012")


@pytest.mark.parametrize(("required", "status"), ((1e-6, "COMPLETE"), (0.001, "OUT_OF_RANGE")))
def test_minimum_load_and_replay(required: float, status: str) -> None:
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
            "minimum_load": load_requirement(required),
            "minimum_target_output_voltage_v": 4,
            "maximum_target_output_voltage_v": 7,
        }
    )
    (entry,) = scan_regulator_feedback_map(
        mapping.model_copy(update={"regulators": (item,)}), regulator_netlist(), "a" * 64
    ).entries
    assert entry.status == status
    assert entry.calculated_output_load_a is not None
    assert type(entry).model_validate_json(entry.model_dump_json()) == entry
    with pytest.raises(ValidationError, match="retained source evidence"):
        type(entry).model_validate({**entry.model_dump(), "calculated_output_load_a": (0, 1)})


def test_minimum_load_requires_tolerances() -> None:
    item = regulator_feedback_map().regulators[0]
    with pytest.raises(ValidationError, match="require reviewed resistor tolerances"):
        type(item).model_validate({**item.model_dump(), "minimum_load": load_requirement(0.001)})


@pytest.mark.parametrize(("limit", "status"), ((0.2, "COMPLETE"), (0.05, "OUT_OF_RANGE")))
def test_maximum_output_load(limit: float, status: str) -> None:
    mapping = regulator_feedback_map()
    item = mapping.regulators[0]
    load = load_requirement(1e-6).model_copy(
        update={
            "maximum_allowed_output_load_a": limit,
            "maximum_load_basis": "Synthetic output rating",
        }
    )
    item = item.model_copy(
        update={
            "upper_resistor": item.upper_resistor.model_copy(
                update={"tolerance_percent": 1, "tolerance_basis": "Synthetic upper"}
            ),
            "lower_resistor": item.lower_resistor.model_copy(
                update={"tolerance_percent": 1, "tolerance_basis": "Synthetic lower"}
            ),
            "minimum_load": load,
            "minimum_target_output_voltage_v": 4,
            "maximum_target_output_voltage_v": 7,
        }
    )
    (entry,) = scan_regulator_feedback_map(
        mapping.model_copy(update={"regulators": (item,)}), regulator_netlist(), "a" * 64
    ).entries
    assert entry.status == status
    assert type(entry).model_validate_json(entry.model_dump_json()) == entry
    if status == "OUT_OF_RANGE":
        with pytest.raises(ValidationError, match="retained source evidence"):
            type(entry).model_validate({**entry.model_dump(), "status": "COMPLETE"})


def test_maximum_load_requires_basis() -> None:
    load = load_requirement(0.001)
    with pytest.raises(ValidationError, match="supplied together"):
        type(load).model_validate({**load.model_dump(), "maximum_allowed_output_load_a": 0.1})
