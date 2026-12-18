"""Opt-in review of same-direction parallel series diodes."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.power_path_models import PowerPathMap, power_path_map_sha256
from kicad_tooling.hwrepo.power_paths import power_path_mismatches
from tests.design_lint_fixtures.power_path_diodes import diode_case

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id="power.mapped_series_path_mismatch"),
]


@pytest.mark.parametrize(
    ("reverse", "dnp", "enabled", "finding"),
    (
        (False, False, True, True),
        (True, False, True, False),
        (False, True, True, False),
        (False, False, False, False),
    ),
)
def test_parallel_diode_direction_and_population(
    reverse: bool, dnp: bool, enabled: bool, finding: bool
) -> None:
    mapping, observed = diode_case()
    path = mapping.paths[0].model_copy(update={"review_parallel_diodes": enabled})
    mapping = mapping.model_copy(update={"paths": (path,)})
    observed = observed.model_copy(
        update={
            "components": {**observed.components, "D2": observed.components["FB1"]},
            "component_symbols": {**observed.component_symbols, "D2": "Device:D"},
            "component_pin_numbers": {**observed.component_pin_numbers, "D2": ("1", "2")},
            "pin_functions": {**observed.pin_functions, "D2.1": "K", "D2.2": "A"},
            "nets": {
                **observed.nets,
                "VIN": (*observed.nets["VIN"], "D2.1" if reverse else "D2.2"),
                "VLOAD": (*observed.nets["VLOAD"], "D2.2" if reverse else "D2.1"),
            },
            "dnp_components": ("D2",) if dnp else (),
        }
    )
    mismatches = power_path_mismatches(mapping, observed)
    assert bool(mismatches) is finding
    if finding:
        assert "parallels" in mismatches[0].issues[0]


def test_parallel_diode_review_requires_direction() -> None:
    from tests.design_lint_fixtures.power_paths import power_path_map

    mapping = power_path_map()
    path = mapping.paths[0]
    with pytest.raises(ValidationError, match="requires a mapped diode direction"):
        PowerPathMap.model_validate(
            {
                **mapping.model_dump(),
                "paths": (path.model_copy(update={"review_parallel_diodes": True}),),
            }
        )


def test_parallel_review_changes_digest() -> None:
    mapping, _ = diode_case()
    path = mapping.paths[0].model_copy(update={"review_parallel_diodes": True})
    assert power_path_map_sha256(mapping) != power_path_map_sha256(
        mapping.model_copy(update={"paths": (path,)})
    )


@pytest.mark.parametrize(
    ("reverse", "dnp", "enabled", "finding"),
    (
        (True, False, True, True),
        (False, False, True, False),
        (True, True, True, False),
        (True, False, False, False),
    ),
)
def test_reverse_diode_bypass_policy(
    reverse: bool, dnp: bool, enabled: bool, finding: bool
) -> None:
    mapping, observed = diode_case()
    path = mapping.paths[0].model_copy(update={"review_reverse_diode_bypass": enabled})
    mapping = mapping.model_copy(update={"paths": (path,)})
    observed = observed.model_copy(
        update={
            "components": {**observed.components, "D2": observed.components["FB1"]},
            "component_symbols": {**observed.component_symbols, "D2": "Device:D"},
            "component_pin_numbers": {**observed.component_pin_numbers, "D2": ("1", "2")},
            "pin_functions": {**observed.pin_functions, "D2.1": "K", "D2.2": "A"},
            "nets": {
                **observed.nets,
                "VIN": (*observed.nets["VIN"], "D2.1" if reverse else "D2.2"),
                "VLOAD": (*observed.nets["VLOAD"], "D2.2" if reverse else "D2.1"),
            },
            "dnp_components": ("D2",) if dnp else (),
        }
    )
    mismatches = power_path_mismatches(mapping, observed)
    assert bool(mismatches) is finding
    if finding:
        assert "reverse-blocking bypass" in mismatches[0].issues[0]


@pytest.mark.parametrize(
    "inventory",
    (("1", "2", "2"), ("1",), ()),
    ids=("duplicate", "missing-terminal", "empty"),
)
def test_inconsistent_diode_inventory_cannot_establish_parallel_branch(
    inventory: tuple[str, ...],
) -> None:
    from kicad_tooling.hwrepo.power_path_parallel_diodes import parallel_diode_issues

    mapping, observed = diode_case()
    path = mapping.paths[0].model_copy(update={"review_parallel_diodes": True})
    observed = observed.model_copy(
        update={
            "components": {**observed.components, "D2": observed.components["FB1"]},
            "component_symbols": {**observed.component_symbols, "D2": "Device:D"},
            "component_pin_numbers": {**observed.component_pin_numbers, "D2": inventory},
            "pin_functions": {**observed.pin_functions, "D2.1": "K", "D2.2": "A"},
            "nets": {
                **observed.nets,
                "VIN": (*observed.nets["VIN"], "D2.2"),
                "VLOAD": (*observed.nets["VLOAD"], "D2.1"),
            },
        }
    )
    assert not parallel_diode_issues(path, observed)
