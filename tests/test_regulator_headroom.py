"""Explicit linear-regulator dropout and input-headroom checks."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.regulator_feedback import scan_regulator_feedback_map
from kicad_tooling.hwrepo.regulator_headroom import RegulatorHeadroomRequirement
from tests.test_regulator_feedback import regulator_feedback_map, regulator_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id="power.regulator_feedback_mismatch"),
]


def headroom(minimum: float) -> RegulatorHeadroomRequirement:
    return RegulatorHeadroomRequirement(
        input_pin="U1.3",
        expected_input_pin_function="VIN",
        input_net="VIN",
        minimum_input_v=minimum,
        maximum_input_v=12,
        maximum_dropout_v=0.5,
        required_margin_v=0.2,
        basis="Synthetic linear regulator at reviewed load",
    )


@pytest.mark.parametrize(("minimum", "status"), ((7, "COMPLETE"), (5.5, "OUT_OF_RANGE")))
def test_headroom_uses_worst_case_setpoint(minimum: float, status: str) -> None:
    mapping = regulator_feedback_map()
    item = mapping.regulators[0].model_copy(
        update={
            "headroom": headroom(minimum),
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
    assert entry.calculated_headroom_margin_v == pytest.approx(
        minimum - 0.5 - entry.calculated_output_maximum_v
    )
    assert type(entry).model_validate_json(entry.model_dump_json()) == entry
    with pytest.raises(ValidationError, match="retained source evidence"):
        type(entry).model_validate({**entry.model_dump(), "calculated_headroom_margin_v": 9})


@pytest.mark.parametrize("fault", ("wrong-net", "wrong-function", "open"))
def test_headroom_requires_native_input_identity(fault: str) -> None:
    mapping = regulator_feedback_map()
    item = mapping.regulators[0].model_copy(update={"headroom": headroom(7)})
    observed = regulator_netlist()
    if fault == "wrong-net":
        observed = observed.model_copy(
            update={"nets": {**observed.nets, "VIN": ("J1.1",), "OTHER": ("U1.3",)}}
        )
    elif fault == "open":
        observed = observed.model_copy(update={"unconnected_nets": {"open": ("U1.3",)}})
    else:
        observed = observed.model_copy(update={"pin_functions": {"U1.3": "EN"}})
    (entry,) = scan_regulator_feedback_map(
        mapping.model_copy(update={"regulators": (item,)}), observed, "a" * 64
    ).entries
    assert entry.status == "INCOMPLETE"
    assert entry.calculated_headroom_margin_v is None


@pytest.mark.parametrize(("limit", "status"), ((12, "COMPLETE"), (11, "OUT_OF_RANGE")))
def test_input_operating_ceiling(limit: float, status: str) -> None:
    mapping = regulator_feedback_map()
    item = mapping.regulators[0].model_copy(
        update={
            "headroom": headroom(7).model_copy(
                update={
                    "maximum_operating_input_v": limit,
                    "operating_limit_basis": "Synthetic operating rating",
                }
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
    assert type(entry).model_validate_json(entry.model_dump_json()) == entry
    if status == "OUT_OF_RANGE":
        with pytest.raises(ValidationError, match="retained source evidence"):
            type(entry).model_validate({**entry.model_dump(), "status": "COMPLETE"})


def test_operating_ceiling_requires_basis() -> None:
    with pytest.raises(ValidationError, match="supplied together"):
        RegulatorHeadroomRequirement.model_validate(
            {
                **headroom(7).model_dump(),
                "maximum_operating_input_v": 12,
            }
        )


def test_headroom_replay_requires_observed_input_assignment() -> None:
    mapping = regulator_feedback_map()
    item = mapping.regulators[0].model_copy(
        update={
            "headroom": headroom(7),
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
    assert entry.status == "COMPLETE"
    for pin_nets in (
        {pin: nets for pin, nets in entry.pin_nets.items() if pin != "U1.3"},
        {**entry.pin_nets, "U1.3": ("OTHER",)},
    ):
        with pytest.raises(ValidationError, match="retained source evidence"):
            type(entry).model_validate({**entry.model_dump(), "pin_nets": pin_nets})
    with pytest.raises(ValidationError, match="retained source evidence"):
        type(entry).model_validate(
            {
                **entry.model_dump(),
                "headroom": {**headroom(7).model_dump(), "input_pin": "U2.3"},
                "pin_nets": {**entry.pin_nets, "U2.3": ("VIN",)},
            }
        )
