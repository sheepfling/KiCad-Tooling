"""Reviewed oscillator output function binding."""

import pytest

from kicad_tooling.hwrepo.oscillator_output_paths import oscillator_output_path_mismatches
from tests.test_oscillator_output_paths import (
    lint_report,
    oscillator_output_netlist,
    oscillator_output_path_map,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="oscillator.output_load_path_mismatch"),
]


@pytest.mark.parametrize("actual", ("OUT", "IN", None))
def test_output_function_is_bound_only_when_authored(actual: str | None) -> None:
    mapping = oscillator_output_path_map()
    (path,) = mapping.paths
    mapping = mapping.model_copy(
        update={"paths": (path.model_copy(update={"expected_output_function": "OUT"}),)}
    )
    observed = oscillator_output_netlist().model_copy(
        update={"pin_functions": {} if actual is None else {"X1.1": actual}}
    )
    mismatches = oscillator_output_path_mismatches(mapping, observed)
    assert bool(mismatches) == (actual != "OUT")
    assert not oscillator_output_path_mismatches(oscillator_output_path_map(), observed)
    if mismatches:
        assert mismatches[0].issues == (f"X1.1 function is {actual or '<unknown>'}; expected OUT",)
        assert lint_report(observed, mapping).status == "REVIEW"


@pytest.mark.parametrize("actual", ("CLK", "DATA", None))
def test_load_function_is_bound_only_when_authored(actual: str | None) -> None:
    mapping = oscillator_output_path_map()
    (path,) = mapping.paths
    first, second = path.load_pins
    mapping = mapping.model_copy(
        update={
            "paths": (
                path.model_copy(
                    update={
                        "load_pins": (first.model_copy(update={"expected_function": "CLK"}), second)
                    }
                ),
            )
        }
    )
    observed = oscillator_output_netlist().model_copy(
        update={"pin_functions": {} if actual is None else {"U2.2": actual}}
    )
    mismatches = oscillator_output_path_mismatches(mapping, observed)
    assert bool(mismatches) == (actual != "CLK")
    assert not oscillator_output_path_mismatches(oscillator_output_path_map(), observed)
    if mismatches:
        assert mismatches[0].issues == (f"U2.2 function is {actual or '<unknown>'}; expected CLK",)
        assert lint_report(observed, mapping).status == "REVIEW"
