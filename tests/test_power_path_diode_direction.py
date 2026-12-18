"""Opt-in diode direction in mapped series power paths."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.power_path_models import (
    PowerPathElementRequirement,
    power_path_map_sha256,
)
from kicad_tooling.hwrepo.power_paths import power_path_mismatches
from tests.design_lint_fixtures.power_paths import power_path_map, power_path_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id="power.mapped_series_path_mismatch"),
]


def diode_case(role: str = "anode"):
    mapping = power_path_map()
    path = mapping.paths[0]
    element = PowerPathElementRequirement.model_validate(
        {
            **path.elements[0].model_dump(),
            "symbol": "Device:D",
            "entry_diode_role": role,
        }
    )
    mapping = mapping.model_copy(
        update={"paths": (path.model_copy(update={"elements": (element,)}),)}
    )
    observed = power_path_netlist()
    observed = observed.model_copy(
        update={
            "component_symbols": {**observed.component_symbols, "FB1": "Device:D"},
            "pin_functions": {"FB1.1": "A", "FB1.2": "K"},
        }
    )
    return mapping, observed


@pytest.mark.parametrize(("role", "mismatch"), (("anode", False), ("cathode", True)))
def test_series_diode_entry_role(role: str, mismatch: bool) -> None:
    mapping, observed = diode_case(role)
    findings = power_path_mismatches(mapping, observed)
    assert bool(findings) is mismatch
    if mismatch:
        assert any("diode direction differs" in issue for issue in findings[0].issues)


def test_missing_native_diode_roles_are_incomplete() -> None:
    mapping, observed = diode_case()
    observed = observed.model_copy(update={"pin_functions": {"FB1.1": "A"}})
    assert any(
        "terminal roles" in issue for issue in power_path_mismatches(mapping, observed)[0].issues
    )


def test_direction_is_opt_in_and_bound_to_map_digest() -> None:
    mapping, observed = diode_case()
    path = mapping.paths[0]
    element = path.elements[0].model_copy(update={"entry_diode_role": None})
    unconstrained = mapping.model_copy(
        update={"paths": (path.model_copy(update={"elements": (element,)}),)}
    )
    assert power_path_map_sha256(mapping) != power_path_map_sha256(unconstrained)
    assert not power_path_mismatches(unconstrained, observed)


def test_non_diode_cannot_declare_diode_direction() -> None:
    element = power_path_map().paths[0].elements[0]
    with pytest.raises(ValidationError, match="supported two-terminal diode"):
        PowerPathElementRequirement.model_validate(
            {**element.model_dump(), "entry_diode_role": "anode"}
        )


@pytest.mark.parametrize("field", ("functions", "inventory", "symbol"))
def test_ambiguous_native_diode_metadata_is_unresolved(field: str) -> None:
    mapping, observed = diode_case()
    if field == "functions":
        update = {"pin_functions": {**observed.pin_functions, "fb1.1": "K"}}
    elif field == "inventory":
        update = {"component_pin_numbers": {**observed.component_pin_numbers, "fb1": ("1", "2")}}
    else:
        update = {"component_symbols": {**observed.component_symbols, "fb1": "Device:D"}}
    findings = power_path_mismatches(mapping, observed.model_copy(update=update))
    assert any(
        "terminal roles are unavailable or ambiguous" in issue for issue in findings[0].issues
    )
