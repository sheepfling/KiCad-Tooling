"""Bounded multi-resistor bypass review."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.power_path_models import PowerPathMap
from kicad_tooling.hwrepo.power_paths import power_path_mismatches
from tests.test_power_path_resistive_bypass import resistive_map, resistive_netlist

RULE_ID = "power.mapped_series_path_mismatch"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def chain_map(max_parts=2):
    mapping = resistive_map()
    path = mapping.paths[0].model_copy(update={"low_resistance_bypass_max_parts": max_parts})
    return mapping.model_copy(update={"paths": (path,)})


def chain_netlist(second_value="0R5", dnp=False):
    observed = resistive_netlist(value="0R5")
    nets = dict(observed.nets)
    nets["VLOAD"] = tuple(pin for pin in nets["VLOAD"] if pin != "R9.2") + ("R10.2",)
    nets["MID"] = ("R9.2", "R10.1")
    second = observed.components["R9"].model_copy(update={"value": second_value})
    return observed.model_copy(
        update={
            "components": {**observed.components, "R10": second},
            "component_symbols": {**observed.component_symbols, "R10": "Device:R"},
            "component_pin_numbers": {**observed.component_pin_numbers, "R10": ("1", "2")},
            "nets": nets,
            "dnp_components": ("R10",) if dnp else (),
        }
    )


@pytest.mark.parametrize(
    ("max_parts", "value", "dnp", "expected"),
    (
        pytest.param(1, "0R5", False, False, id="single-part-default"),
        pytest.param(2, "0R5", False, True, id="two-part-threshold"),
        pytest.param(2, "1", False, False, id="total-too-high"),
        pytest.param(2, "unknown", False, False, id="unknown-value"),
        pytest.param(2, "0R5", True, False, id="dnp"),
    ),
)
def test_bounded_resistive_chain(max_parts, value, dnp, expected):
    mismatches = power_path_mismatches(chain_map(max_parts), chain_netlist(value, dnp))
    assert bool(mismatches) == expected
    if expected:
        expected_issue = (
            "R9 → R10 is a 1 ohm resistor chain across VIN and VLOAD; "
            "review possible series-path bypass"
        )
        assert mismatches[0].issues == (expected_issue,)


def test_chain_limit_is_validated():
    raw = chain_map().model_dump(mode="json")
    raw["paths"][0]["low_resistance_bypass_max_parts"] = 4
    with pytest.raises(ValidationError):
        PowerPathMap.model_validate_json(__import__("json").dumps(raw))


def test_named_part_can_still_participate_in_a_multi_part_bypass():
    mapping = chain_map()
    path = mapping.paths[0].model_copy(update={"forbidden_bypass_references": ("R9",)})
    mapping = mapping.model_copy(update={"paths": (path,)})
    (mismatch,) = power_path_mismatches(mapping, chain_netlist())
    assert any("R9 → R10 is a 1 ohm resistor chain" in issue for issue in mismatch.issues)
