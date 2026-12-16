"""Optional exact identity checks for mapped series power elements."""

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


def _mapped_identity():
    path_map = power_path_map()
    path = path_map.paths[0]
    element = path.elements[0].model_copy(update={"value": "Ferrite bead", "part_id": "BEAD-001"})
    return path_map.model_copy(
        update={"paths": (path.model_copy(update={"elements": (element,)}),)}
    )


def _observed_identity(*, value: str = "Ferrite bead", part_id: str | None = "BEAD-001"):
    observed = power_path_netlist()
    component = observed.components["FB1"].model_copy(update={"value": value, "part_id": part_id})
    return observed.model_copy(update={"components": {**observed.components, "FB1": component}})


@pytest.mark.parametrize(
    ("value", "part_id", "expected"),
    (
        pytest.param("Ferrite bead", "BEAD-001", (), id="exact-control"),
        pytest.param("Zero ohm", "BEAD-001", ("value is Zero ohm",), id="changed-value"),
        pytest.param("Ferrite bead", "BEAD-002", ("PART_ID is BEAD-002",), id="changed-part"),
        pytest.param("Ferrite bead", None, ("PART_ID is <missing>",), id="missing-part"),
    ),
)
def test_mapped_element_identity_is_checked(value, part_id, expected):
    mismatches = power_path_mismatches(
        _mapped_identity(), _observed_identity(value=value, part_id=part_id)
    )
    if not expected:
        assert not mismatches
    else:
        assert len(mismatches) == 1
        assert all(
            any(fragment in issue for issue in mismatches[0].issues) for fragment in expected
        )


def test_unconstrained_element_identity_preserves_legacy_digest_and_behavior():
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

    encoded = json.dumps(legacy, separators=(",", ":"), ensure_ascii=False).encode()
    assert power_path_map_sha256(path_map) == hashlib.sha256(encoded).hexdigest()
    assert not power_path_mismatches(path_map, _observed_identity(value="Other", part_id=None))


def test_identity_changes_map_digest():
    assert power_path_map_sha256(_mapped_identity()) != power_path_map_sha256(power_path_map())
