"""Optional exact endpoint values for mapped power paths."""

import hashlib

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
    ("endpoint", "value", "issue"),
    (
        pytest.param("start", "Synthetic source", None, id="source-control"),
        pytest.param("end", "Synthetic controller", None, id="load-control"),
        pytest.param("start", "Other source", "J1 value is Synthetic source", id="source-change"),
        pytest.param("end", "Other load", "U1 value is Synthetic controller", id="load-change"),
    ),
)
def test_endpoint_value_is_checked(endpoint: str, value: str, issue: str | None) -> None:
    path_map = power_path_map()
    path = path_map.paths[0]
    updated = getattr(path, endpoint).model_copy(update={"value": value})
    path_map = path_map.model_copy(update={"paths": (path.model_copy(update={endpoint: updated}),)})
    mismatches = power_path_mismatches(path_map, power_path_netlist())
    if issue is None:
        assert not mismatches
    else:
        assert len(mismatches) == 1
        assert any(issue in item for item in mismatches[0].issues)


def test_unset_endpoint_values_preserve_legacy_digest():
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
    import json

    data = json.dumps(legacy, separators=(",", ":"), ensure_ascii=False).encode()
    assert power_path_map_sha256(path_map) == hashlib.sha256(data).hexdigest()
