"""Optional native pin signatures for mapped series power elements."""

import hashlib
import json

import pytest

from kicad_tooling.hwrepo.power_path_models import power_path_map_sha256
from kicad_tooling.hwrepo.power_paths import power_path_mismatches
from tests.design_lint_fixtures.power_paths import power_path_map, power_path_netlist

RULE_ID = "power.mapped_series_path_mismatch"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


@pytest.mark.parametrize(
    ("field", "expected", "issue"),
    (
        pytest.param("side_a_function", "1", None, id="function-control"),
        pytest.param("side_a_function", "K", "FB1.1 native pin function", id="function-change"),
        pytest.param("side_b_electrical_type", "passive", None, id="type-control"),
        pytest.param(
            "side_b_electrical_type",
            "power_in",
            "FB1.2 native pin electrical type",
            id="type-change",
        ),
    ),
)
def test_element_pin_signature_is_checked(field: str, expected: str, issue: str | None) -> None:
    observed = power_path_netlist().model_copy(
        update={
            "pin_functions": {"FB1.1": "1"},
            "pin_electrical_types": {"FB1.2": "passive"},
        }
    )
    path_map = power_path_map()
    path = path_map.paths[0]
    element = path.elements[0].model_copy(update={field: expected})
    path_map = path_map.model_copy(
        update={"paths": (path.model_copy(update={"elements": (element,)}),)}
    )
    mismatches = power_path_mismatches(path_map, observed)
    if issue is None:
        assert not mismatches
    else:
        assert len(mismatches) == 1
        assert any(issue in item for item in mismatches[0].issues)


def test_unset_element_pin_signatures_preserve_digest() -> None:
    path_map = power_path_map()
    legacy = path_map.model_dump(mode="json")
    for path in legacy["paths"]:
        path.pop("forbidden_bypass_references")
        path.pop("review_low_resistance_bypass")
        path.pop("low_resistance_bypass_max_parts")
        path.pop("low_resistance_bypass_max_ohms")
        path["start"].pop("value")
        path["end"].pop("value")
        for element in path["elements"]:
            for field in (
                "value",
                "part_id",
                "side_a_function",
                "side_b_function",
                "side_a_electrical_type",
                "side_b_electrical_type",
            ):
                element.pop(field)
    data = json.dumps(legacy, separators=(",", ":"), ensure_ascii=False).encode()
    assert power_path_map_sha256(path_map) == hashlib.sha256(data).hexdigest()
