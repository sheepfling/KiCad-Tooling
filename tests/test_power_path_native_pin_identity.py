"""Power paths compare native pin numbers exactly and references case-insensitively."""

import pytest

from kicad_tooling.hwrepo.power_paths import power_path_endpoint_issues, power_path_mismatches
from tests.design_lint_fixtures.power_paths import power_path_map, power_path_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id="power.mapped_series_path_mismatch"),
]


def test_endpoint_preserves_native_pin_case() -> None:
    observed = power_path_netlist()
    endpoint = power_path_map().paths[0].start
    observed = observed.model_copy(
        update={
            "component_pin_numbers": {**observed.component_pin_numbers, "J1": ("A", "a")},
            "nets": {**observed.nets, "VIN": ("J1.A", "FB1.1")},
        }
    )
    assert not power_path_endpoint_issues(endpoint.model_copy(update={"pin": "j1.A"}), observed)
    assert power_path_endpoint_issues(endpoint.model_copy(update={"pin": "J1.a"}), observed)


def test_element_preserves_native_pin_case() -> None:
    mapping = power_path_map()
    path = mapping.paths[0]
    element = path.elements[0].model_copy(update={"side_a_pin": "FB1.a", "side_b_pin": "FB1.B"})
    mapping = mapping.model_copy(
        update={"paths": (path.model_copy(update={"elements": (element,)}),)}
    )
    observed = power_path_netlist()
    observed = observed.model_copy(
        update={
            "component_pin_numbers": {**observed.component_pin_numbers, "FB1": ("A", "a", "B")},
            "nets": {**observed.nets, "VIN": ("J1.1", "FB1.A"), "VLOAD": ("FB1.B", "U1.3")},
        }
    )
    assert power_path_mismatches(mapping, observed)
    element = element.model_copy(update={"side_a_pin": "FB1.A"})
    mapping = mapping.model_copy(
        update={"paths": (path.model_copy(update={"elements": (element,)}),)}
    )
    observed = observed.model_copy(
        update={"component_pin_numbers": {**observed.component_pin_numbers, "FB1": ("A", "B")}}
    )
    assert not power_path_mismatches(mapping, observed)


def test_distinct_native_pin_numbers_are_valid_in_contract() -> None:
    element = power_path_map().paths[0].elements[0]
    updated = type(element).model_validate(
        {**element.model_dump(), "side_a_pin": "FB1.A", "side_b_pin": "fb1.a"}
    )
    assert updated.side_a_pin == "FB1.A"
