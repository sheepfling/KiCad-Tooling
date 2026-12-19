"""Retained regulator calculations must reproduce their exact source bounds."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.regulator_divider_power import RegulatorDividerPowerLimits
from kicad_tooling.hwrepo.regulator_feedback import scan_regulator_feedback_map
from kicad_tooling.hwrepo.regulator_feedback_models import FeedbackInputCurrentBounds
from tests.test_regulator_feedback import regulator_feedback_map, regulator_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id="power.regulator_feedback_mismatch"),
]


def test_regulator_replays_voltage_and_power() -> None:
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
            "feedback_input_current": FeedbackInputCurrentBounds(
                minimum_a=-1e-6, maximum_a=1e-6, basis="Synthetic current"
            ),
            "power_limits": RegulatorDividerPowerLimits(
                upper_allowable_w=0.1,
                lower_allowable_w=0.1,
                maximum_utilization_fraction=0.8,
                basis="Synthetic limit",
            ),
            "minimum_target_output_voltage_v": 4,
            "maximum_target_output_voltage_v": 7,
        }
    )
    (entry,) = scan_regulator_feedback_map(
        mapping.model_copy(update={"regulators": (item,)}), regulator_netlist(), "a" * 64
    ).entries
    assert entry.status == "COMPLETE"
    assert type(entry).model_validate_json(entry.model_dump_json()) == entry
    for changes in (
        {"calculated_output_maximum_v": 6.5},
        {"calculated_upper_power_maximum_w": 0.01},
        {"nominal_resistance_decimal_ohms": {"R1": "180001", "R2": "33000"}},
        {"resistor_order": ("R2", "R1")},
        {"target_output_maximum_v": 4},
    ):
        with pytest.raises(ValidationError, match="retained source evidence"):
            type(entry).model_validate({**entry.model_dump(), **changes})


def test_regulator_nominal_results_also_require_replay_evidence() -> None:
    (entry,) = scan_regulator_feedback_map(
        regulator_feedback_map(), regulator_netlist(), "a" * 64
    ).entries
    assert entry.calculated_output_minimum_v is not None
    with pytest.raises(ValidationError, match="retained source evidence"):
        type(entry).model_validate({**entry.model_dump(), "nominal_resistance_decimal_ohms": {}})


def test_regulator_replay_binds_each_topology_role() -> None:
    (entry,) = scan_regulator_feedback_map(
        regulator_feedback_map(), regulator_netlist(), "a" * 64
    ).entries
    for changes in (
        {"pin_nets": {**entry.pin_nets, "R1.1": ("OTHER",)}},
        {"output_net": "OTHER"},
        {"reference_net": "OTHER"},
        {"feedback_net": "OTHER"},
        {"mapped_pins": None},
    ):
        with pytest.raises(ValidationError, match="retained source evidence"):
            type(entry).model_validate({**entry.model_dump(), **changes})
