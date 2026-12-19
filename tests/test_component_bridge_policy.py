"""Project policy for opt-in component bridge screens."""

from typing import Literal

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_rule_types import DesignLintRuleId
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.design_lint_fixtures import coach
from tests.test_two_pin_passive_open import passive_open_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint]


def bridge_source(symbol: str, value: str, second: str) -> NetlistContract:
    source = passive_open_netlist(state="connected")
    return source.model_copy(
        update={
            "components": {"R1": source.components["R1"].model_copy(update={"value": value})},
            "component_symbols": {"R1": symbol},
            "nets": {"+3V3": ("R1.1",), second: ("R1.2",)},
        }
    )


@pytest.mark.parametrize(
    "rule,symbol,value,second",
    [
        ("component.zero_ohm_rail_bridge", "Device:R", "0R", "+5V"),
        ("component.zero_ohm_ground_bridge", "Device:R", "0R", "GND"),
        ("component.fuse_ground_bridge", "Device:Fuse", "1A", "GND"),
        ("component.ferrite_ground_bridge", "Device:FerriteBead", "100R", "GND"),
    ],
)
def test_bridge_policy_preserves_review_block_and_off(
    rule: DesignLintRuleId, symbol: str, value: str, second: str
) -> None:
    source = coach(bridge_source(symbol, value, second))
    default = evaluate("synthetic-bridge", source, DesignLintPolicy())
    assert not any(f.rule_id == rule for f in default.findings)
    modes: tuple[tuple[Literal["review", "block", "off"], str], ...] = (
        ("review", "OPEN"),
        ("block", "OPEN"),
        ("off", "RULE_OFF"),
    )
    for mode, disposition in modes:
        policy = DesignLintPolicy(
            rules=(DesignLintRuleOverride(rule_id=rule, mode=mode, reason="Synthetic review"),)
        )
        report = evaluate("synthetic-bridge", source, policy)
        (finding,) = (f for f in report.findings if f.rule_id == rule)
        assert finding.mode == mode
        assert finding.disposition == disposition
        if mode == "block":
            assert report.status == "FAIL"
        if mode == "off":
            assert finding.reason == "Synthetic review"
