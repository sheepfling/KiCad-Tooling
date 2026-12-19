"""Check compound native connector supply roles against return-like nets."""

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from tests.design_lint_fixtures import coach
from tests.design_lint_fixtures.power_pin_net_roles import positive_supply_on_return_netlist

RULE = "power.pin_function_net_role_conflict"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.connector_lint,
    pytest.mark.design_lint_rule(rule_id=RULE),
]


def _source():
    source = positive_supply_on_return_netlist()
    return source.model_copy(
        update={
            "components": {"J1": source.components["U1"]},
            "component_symbols": {"J1": "Lint:Port"},
            "component_pin_numbers": {"J1": ("1", "2")},
            "complete_symbol_inventories": ("J1",),
            "pin_functions": {"J1.1": "USB_VBUS", "J1.2": "GND"},
            "pin_electrical_types": {"J1.1": "passive", "J1.2": "passive"},
            "nets": {"GND": ("J1.1", "J1.2")},
        }
    )


def test_compound_connector_supply_on_return_is_reviewed() -> None:
    report = evaluate("synthetic", coach(_source()), DesignLintPolicy())
    finding = next(item for item in report.findings if item.rule_id == RULE)
    assert finding.evidence["J1.1"] == ("native_function=USB_VBUS", "pin_role=positive_supply:vbus")
    assert finding.evidence["assigned_net"] == ("GND",)


@pytest.mark.parametrize("case", ("separate", "incomplete", "signal", "dnp", "ambiguous"))
def test_compound_supply_role_controls(case: str) -> None:
    source = _source()
    updates = {
        "separate": {"nets": {"+5V": ("J1.1",), "GND": ("J1.2",)}},
        "incomplete": {"complete_symbol_inventories": ()},
        "signal": {"pin_functions": {"J1.1": "USB_VBUS_SENSE", "J1.2": "GND"}},
        "dnp": {"dnp_components": ("J1",)},
        "ambiguous": {"nets": {"GND": ("J1.1", "J1.2"), "OTHER": ("J1.1",)}},
    }
    report = evaluate(
        "synthetic", coach(source.model_copy(update=updates[case])), DesignLintPolicy()
    )
    assert not any(item.rule_id == RULE for item in report.findings)
