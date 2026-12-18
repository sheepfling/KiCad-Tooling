"""Shared power-good signals require evidence of compatible native outputs."""

import pytest

from kicad_tooling.hwrepo.power_sequence_models import PowerSequenceMap
from kicad_tooling.hwrepo.power_sequence_shared_outputs import shared_power_good_issues
from kicad_tooling.hwrepo.power_sequences import power_sequence_mismatches
from tests.power_sequence_support import power_sequence_pullup_netlist
from tests.test_power_sequence_parallel_pullups import _sequence

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


def _shared():
    data = _sequence().model_dump()
    first, second = data["stages"]
    second["power_good"] = {
        **first["power_good"],
        "reference": "U2",
        "pin": "U2.3",
        "part_id": "SYNTH-REG-B",
    }
    second["power_good_pullup"] = first["power_good_pullup"].copy()
    return PowerSequenceMap.model_validate(data)


@pytest.mark.design_lint_rule(rule_id="power.mapped_sequence_dependency_mismatch")
@pytest.mark.parametrize("native_type", ("open_collector", "output", None))
def test_shared_power_good_requires_sinking_outputs(native_type):
    observed = power_sequence_pullup_netlist()
    nets = {**observed.nets, "GOOD_A": (*observed.nets["GOOD_A"], "U2.3")}
    types = {"U1.3": "open_collector"}
    if native_type is not None:
        types["U2.3"] = native_type
    observed = observed.model_copy(update={"nets": nets, "pin_electrical_types": types})
    issues = power_sequence_mismatches(_shared(), observed)
    assert bool(issues) == (native_type != "open_collector")
    if issues:
        assert any(
            "U2.3" in issue and "open_collector" in issue
            for item in issues
            for issue in item.issues
        )


@pytest.mark.design_lint_rule(rule_id="power.mapped_sequence_dependency_mismatch")
def test_repeated_mapping_of_one_physical_output_is_not_a_shared_driver():
    data = _shared().model_dump()
    first, second = data["stages"]
    second["output"] = {**first["output"], "pin": "U1.4", "net": "RAIL_B"}
    second["power_good"] = first["power_good"].copy()
    second["enable"] = {**first["output"], "pin": "U1.5", "net": "GOOD_A"}
    sequence = PowerSequenceMap.model_validate(data)
    assert not shared_power_good_issues(
        sequence, sequence.stages[0], power_sequence_pullup_netlist()
    )


@pytest.mark.design_lint_rule(rule_id="power.mapped_sequence_dependency_mismatch")
def test_repeated_native_resistor_assignment_cannot_establish_parallel_pullup() -> None:
    from kicad_tooling.hwrepo.power_sequence_parallel_pullups import (
        other_power_good_resistor_branches,
    )

    observed = power_sequence_pullup_netlist()
    observed = observed.model_copy(
        update={
            "components": {**observed.components, "R2": observed.components["R1"]},
            "component_symbols": {**observed.component_symbols, "R2": "Device:R"},
            "component_pin_numbers": {**observed.component_pin_numbers, "R2": ("1", "2")},
            "nets": {
                **observed.nets,
                "GOOD_A": (*observed.nets["GOOD_A"], "R2.1", "R2.1"),
                "VIO": (*observed.nets["VIO"], "R2.2"),
            },
        }
    )
    assert not other_power_good_resistor_branches(observed, "R1", "GOOD_A")
