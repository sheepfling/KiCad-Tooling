"""Check oscillator series-resistor bounds before float rounding."""

import pytest

from kicad_tooling.hwrepo.oscillator_output_paths import oscillator_output_path_mismatches
from tests.test_oscillator_output_paths import oscillator_output_netlist, oscillator_output_path_map

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="oscillator.output_load_path_mismatch"),
]


@pytest.mark.parametrize(("value", "mismatch"), (("47R", False), ("47.0000000000000001R", True)))
def test_oscillator_resistance_bound_before_rounding(value: str, mismatch: bool) -> None:
    observed = oscillator_output_netlist(resistor_value=value)
    results = oscillator_output_path_mismatches(oscillator_output_path_map(), observed)
    assert bool(results) == mismatch
    if mismatch:
        assert "47.0000000000000001 ohms" in results[0].issues[0]
