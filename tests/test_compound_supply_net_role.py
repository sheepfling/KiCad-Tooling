"""Check compound native connector supply roles against return-like nets."""

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from tests.design_lint_fixtures import coach
from tests.design_lint_fixtures.compound_connector_supply import compound_connector_supply

RULE = "power.pin_function_net_role_conflict"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.connector_lint,
    pytest.mark.design_lint_rule(rule_id=RULE),
]


def test_compound_connector_supply_on_return_is_reviewed() -> None:
    report = evaluate("synthetic", coach(compound_connector_supply()), DesignLintPolicy())
    finding = next(item for item in report.findings if item.rule_id == RULE)
    assert finding.evidence["J1.1"] == ("native_function=USB_VBUS", "pin_role=positive_supply:vbus")
    assert finding.evidence["assigned_net"] == ("GND",)


@pytest.mark.parametrize("case", ("separate", "incomplete", "signal", "dnp", "ambiguous"))
def test_compound_supply_role_controls(case: str) -> None:
    source = compound_connector_supply()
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
