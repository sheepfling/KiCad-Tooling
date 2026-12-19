"""Review open passive connector contacts with bounded compound supply names."""

import pytest

from kicad_tooling.hwrepo.connector_return_pins import unconnected_named_connector_pins
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from tests.design_lint_fixtures import coach
from tests.design_lint_fixtures.connector_unconnected_named_power_input import (
    named_power_input_netlist,
)

RULE = "connector.unconnected_supply_pin"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.design_lint_rule(rule_id=RULE),
]


@pytest.mark.parametrize("electrical_type", ("passive", "power_out"))
def test_compound_supply_open_requests_review(electrical_type: str) -> None:
    source = named_power_input_netlist(function="USB_VBUS", electrical_type=electrical_type)
    source = source.model_copy(update={"complete_symbol_inventories": ("J1",)})
    (pin,) = unconnected_named_connector_pins(source)
    assert (pin.pin, pin.function, pin.category) == ("J1.1", "USB_VBUS", "supply")
    findings = evaluate("synthetic", coach(source), DesignLintPolicy()).findings
    assert any(item.rule_id == RULE and item.subject == "J1.1: USB_VBUS" for item in findings)


@pytest.mark.parametrize("function", ("USB_VBUS_SENSE", "USB_SHIELD", "Pin_1", "SIGNAL"))
def test_non_supply_passive_functions_remain_quiet(function: str) -> None:
    source = named_power_input_netlist(function=function, electrical_type="passive")
    assert not unconnected_named_connector_pins(source)


@pytest.mark.parametrize("case", ("assigned", "dnp", "incomplete", "input"))
def test_compound_supply_open_controls(case: str) -> None:
    source = named_power_input_netlist(
        function="USB_VBUS",
        electrical_type="input" if case == "input" else "passive",
        assigned=case == "assigned",
        dnp=case == "dnp",
    )
    if case != "incomplete":
        source = source.model_copy(update={"complete_symbol_inventories": ("J1",)})
    else:
        assert not unconnected_named_connector_pins(source)
        return
    assert not unconnected_named_connector_pins(source)
