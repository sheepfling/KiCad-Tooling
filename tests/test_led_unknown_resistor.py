"""Review unknown fitted resistor branches on mapped LED paths."""

import pytest

from kicad_tooling.hwrepo.led_current_range import scan_led_current_map
from tests.design_lint_fixtures.led_current import led_current_map, led_current_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id="component.mapped_led_current_range_mismatch"),
]


@pytest.mark.parametrize("case", ("unknown", "dnp", "unrelated"))
def test_led_unknown_resistor_branch_is_reviewed(case: str) -> None:
    observed = led_current_netlist(extra_resistor=True)
    components = dict(observed.components)
    components["R2"] = components["R2"].model_copy(update={"value": "unknown"})
    nets = dict(observed.nets)
    if case == "unrelated":
        nets["+3V3"] = tuple(pin for pin in nets["+3V3"] if pin != "R2.1")
        nets["LED_A"] = tuple(pin for pin in nets["LED_A"] if pin != "R2.2")
        nets["AUX1"] = ("R2.1",)
        nets["AUX2"] = ("R2.2",)
    observed = observed.model_copy(
        update={
            "components": components,
            "nets": nets,
            "dnp_components": ("R2",) if case == "dnp" else (),
        }
    )
    (entry,) = scan_led_current_map(led_current_map(), observed, "a" * 64)
    assert entry.status == ("INCOMPLETE" if case == "unknown" else "MATCHED")
    if case == "unknown":
        assert any("R2" in issue for issue in entry.issues)
