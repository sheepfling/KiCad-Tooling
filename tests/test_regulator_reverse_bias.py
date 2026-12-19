"""Reviewed regulator power-off reverse-bias limits."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.regulator_feedback import scan_regulator_feedback_map
from kicad_tooling.hwrepo.regulator_reverse_bias import RegulatorReverseBiasRequirement
from tests.test_regulator_feedback import regulator_feedback_map, regulator_netlist
from tests.test_regulator_thermal import supply

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id="power.regulator_feedback_mismatch"),
]


@pytest.mark.parametrize(("limit", "status"), ((3, "COMPLETE"), (2, "OUT_OF_RANGE")))
def test_reverse_bias_limit_and_replay(limit: float, status: str) -> None:
    mapping = regulator_feedback_map()
    item = mapping.regulators[0].model_copy(
        update={
            "headroom": supply(),
            "reverse_bias": RegulatorReverseBiasRequirement(
                maximum_off_output_v=3.3,
                minimum_off_input_v=0.3,
                maximum_reverse_voltage_v=limit,
                basis="Synthetic off-state limits",
            ),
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
    assert entry.calculated_reverse_voltage_v == 3
    assert type(entry).model_validate_json(entry.model_dump_json()) == entry
    with pytest.raises(ValidationError, match="retained source evidence"):
        type(entry).model_validate({**entry.model_dump(), "calculated_reverse_voltage_v": 0})


def test_reverse_bias_requires_mapped_input() -> None:
    item = regulator_feedback_map().regulators[0]
    reverse = RegulatorReverseBiasRequirement(
        maximum_off_output_v=3.3,
        minimum_off_input_v=0,
        maximum_reverse_voltage_v=0.3,
        basis="Synthetic off-state limits",
    )
    with pytest.raises(ValidationError, match="requires mapped input bounds"):
        type(item).model_validate({**item.model_dump(), "reverse_bias": reverse})
