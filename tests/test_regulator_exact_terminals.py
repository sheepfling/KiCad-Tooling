"""Exact native terminal regressions for regulator feedback."""

import pytest

from tests.test_regulator_feedback import regulator_feedback_map, regulator_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id="power.regulator_feedback_mismatch"),
]


@pytest.mark.parametrize("fault", (False, True))
def test_feedback_requires_exact_native_terminal(fault: bool) -> None:
    from kicad_tooling.hwrepo.regulator_feedback import scan_regulator_feedback_map

    observed = regulator_netlist()
    observed = observed.model_copy(
        update={
            "component_pin_numbers": {**observed.component_pin_numbers, "R2": ("1", "A")},
            "nets": {
                net: tuple(
                    "R2.a" if fault and pin == "R2.2" else "R2.A" if pin == "R2.2" else pin
                    for pin in pins
                )
                for net, pins in observed.nets.items()
            },
        }
    )
    spec = regulator_feedback_map()
    regulator = spec.regulators[0]
    lower = regulator.lower_resistor.model_copy(update={"rail_pin": "R2.A"})
    spec = spec.model_copy(
        update={"regulators": (regulator.model_copy(update={"lower_resistor": lower}),)}
    )
    entry = scan_regulator_feedback_map(spec, observed, "a" * 64).entries[0]
    assert entry.status == ("INCOMPLETE" if fault else "COMPLETE")
    assert (entry.calculated_output_minimum_v is None) is fault


def test_feedback_contract_distinguishes_case_sensitive_pin_numbers() -> None:
    from kicad_tooling.hwrepo.regulator_feedback_topology import RegulatorFeedbackPins

    spec = regulator_feedback_map()
    regulator = spec.regulators[0]
    validated = type(regulator).model_validate(
        {**regulator.model_dump(), "output_pin": "U1.A", "feedback_pin": "U1.a"}
    )
    pins = RegulatorFeedbackPins(
        output=validated.output_pin,
        feedback=validated.feedback_pin,
        upper_rail="R1.1",
        upper_feedback="R1.2",
        lower_feedback="R2.1",
        lower_reference="R2.2",
    )
    assert pins.output != pins.feedback


def test_feedback_function_metadata_requires_exact_pin_number() -> None:
    from kicad_tooling.hwrepo.regulator_feedback import scan_regulator_feedback_map

    observed = regulator_netlist()
    observed = observed.model_copy(
        update={
            "component_pin_numbers": {**observed.component_pin_numbers, "U1": ("1", "A", "3", "4")},
            "nets": {
                net: tuple("U1.A" if pin == "U1.2" else pin for pin in pins)
                for net, pins in observed.nets.items()
            },
            "pin_functions": {
                **{pin: value for pin, value in observed.pin_functions.items() if pin != "U1.2"},
                "U1.a": "FB",
            },
        }
    )
    spec = regulator_feedback_map()
    regulator = spec.regulators[0].model_copy(update={"feedback_pin": "U1.A"})
    entry = scan_regulator_feedback_map(
        spec.model_copy(update={"regulators": (regulator,)}), observed, "a" * 64
    ).entries[0]
    assert entry.status == "INCOMPLETE"
    assert any("U1.A has no native symbol pin function" in issue for issue in entry.issues)
