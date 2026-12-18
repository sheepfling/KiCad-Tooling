"""Single pull-up models must not silently ignore parallel fitted resistors."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.power_sequence_models import PowerSequenceMap
from kicad_tooling.hwrepo.power_sequences import power_sequence_mismatches
from tests.power_sequence_support import power_sequence_map, power_sequence_pullup_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


def _sequence():
    data = power_sequence_map().model_dump()
    data["stages"][0]["power_good_pullup"] = {
        "reference": "R1",
        "footprint": "Synthetic:R0603",
        "part_id": "SYNTH-R",
        "supply_net": "VIO",
        "minimum_ohms": 4700,
        "maximum_ohms": 10000,
        "basis": "Synthetic single pull-up",
    }
    return PowerSequenceMap.model_validate(data)


@pytest.mark.design_lint_rule(rule_id="power.mapped_sequence_dependency_mismatch")
@pytest.mark.parametrize("fitted", (False, True))
@pytest.mark.parametrize("value", ("4k7", "0", "unspecified"))
def test_native_parallel_path_requires_separate_model(fitted, value):
    observed = power_sequence_pullup_netlist()
    components = dict(observed.components)
    components["R2"] = components["R1"].model_copy(update={"value": value})
    observed = observed.model_copy(
        update={
            "components": components,
            "component_symbols": {**observed.component_symbols, "R2": "Device:R"},
            "component_pin_numbers": {**observed.component_pin_numbers, "R2": ("1", "2")},
            "nets": {
                **observed.nets,
                "GOOD_A": (*observed.nets["GOOD_A"], "R2.1"),
                "VIO": (*observed.nets["VIO"], "R2.2"),
            },
            "dnp_components": () if fitted else ("R2",),
        }
    )
    issues = power_sequence_mismatches(_sequence(), observed)
    assert bool(issues) == fitted
    if fitted:
        assert "parallel path" in " ".join(issues[0].issues)


def test_distinct_declared_pullups_for_one_signal_are_rejected():
    data = _sequence().model_dump()
    first, second = data["stages"]
    second["power_good"] = {
        **first["power_good"],
        "reference": "U2",
        "pin": "U2.3",
        "part_id": "SYNTH-REG-B",
    }
    second["power_good_pullup"] = {**first["power_good_pullup"], "reference": "R2"}
    with pytest.raises(ValidationError, match="Parallel power-good pull-ups"):
        PowerSequenceMap.model_validate(data)


@pytest.mark.design_lint_rule(rule_id="power.mapped_sequence_dependency_mismatch")
@pytest.mark.parametrize("fitted", (False, True))
def test_other_rail_branch_requires_review(fitted):
    observed = power_sequence_pullup_netlist()
    observed = observed.model_copy(
        update={
            "components": {**observed.components, "R2": observed.components["R1"]},
            "component_symbols": {**observed.component_symbols, "R2": "Device:R"},
            "component_pin_numbers": {**observed.component_pin_numbers, "R2": ("1", "2")},
            "nets": {
                **observed.nets,
                "GOOD_A": (*observed.nets["GOOD_A"], "R2.1"),
                "OTHER_RAIL": ("R2.2",),
            },
            "dnp_components": () if fitted else ("R2",),
        }
    )
    issues = power_sequence_mismatches(_sequence(), observed)
    assert bool(issues) == fitted
    if fitted:
        assert "R2 connects power-good to OTHER_RAIL" in " ".join(issues[0].issues)
