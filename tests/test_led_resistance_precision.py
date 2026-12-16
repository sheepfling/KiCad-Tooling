"""LED series-resistor bounds retain the native decimal value."""

import pytest

from kicad_tooling.hwrepo.led_current_range import scan_led_current_map
from tests.design_lint_fixtures.led_current import led_current_map, led_current_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id="component.mapped_led_current_range_mismatch"),
]


@pytest.mark.parametrize(
    ("value", "status"), (("470R", "MATCHED"), ("470.00000000000000001R", "OUT_OF_RANGE"))
)
def test_led_nominal_resistance_bound_before_rounding(value: str, status: str) -> None:
    mapping = led_current_map()
    (item,) = mapping.leds
    resistor = item.resistor.model_copy(
        update={"minimum_nominal_resistance_ohms": 470, "maximum_nominal_resistance_ohms": 470}
    )
    mapping = mapping.model_copy(update={"leds": (item.model_copy(update={"resistor": resistor}),)})
    (entry,) = scan_led_current_map(mapping, led_current_netlist(resistor_value=value), "a" * 64)
    assert entry.status == status
    assert entry.resistance_ohms == 470
    if status == "OUT_OF_RANGE":
        assert any("470.00000000000000001 Ω" in issue for issue in entry.issues)
