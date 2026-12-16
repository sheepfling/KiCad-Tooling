"""Review unparsed fitted resistor bridges across oscillator series paths."""

import pytest

from kicad_tooling.hwrepo.models import ComponentContract
from kicad_tooling.hwrepo.oscillator_output_paths import oscillator_output_path_mismatches
from tests.test_oscillator_output_paths import oscillator_output_netlist, oscillator_output_path_map

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="oscillator.output_load_path_mismatch"),
]


@pytest.mark.parametrize("case", ("unknown", "dnp", "unrelated"))
def test_unknown_resistor_bridge_is_reviewed(case: str) -> None:
    observed = oscillator_output_netlist(fault="extra-parallel-resistor")
    nets = dict(observed.nets)
    if case == "unrelated":
        nets["CLK_LOAD"] = tuple(pin for pin in nets["CLK_LOAD"] if pin != "R2.2")
        nets["AUX"] = ("R2.2",)
    observed = observed.model_copy(
        update={
            "nets": nets,
            "components": {
                **observed.components,
                "R2": ComponentContract(value="unknown", footprint="Synthetic:R_0603"),
            },
            "dnp_components": ("R2",) if case == "dnp" else (),
        }
    )
    mismatches = oscillator_output_path_mismatches(oscillator_output_path_map(), observed)
    assert bool(mismatches) == (case == "unknown")
    if mismatches:
        assert any(
            "R2 with unsupported value also bridges" in issue for issue in mismatches[0].issues
        )
