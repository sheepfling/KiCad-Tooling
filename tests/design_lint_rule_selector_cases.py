"""Theme-owned design-lint selector case registry."""

from __future__ import annotations

from tests.design_lint_rule_selector_cases_bus import BUS_RULE_NODE_CASES
from tests.design_lint_rule_selector_cases_component import COMPONENT_RULE_NODE_CASES
from tests.design_lint_rule_selector_cases_connector import CONNECTOR_RULE_NODE_CASES
from tests.design_lint_rule_selector_cases_net import NET_RULE_NODE_CASES
from tests.design_lint_rule_selector_cases_pcb import PCB_RULE_NODE_CASES
from tests.design_lint_rule_selector_cases_power import POWER_RULE_NODE_CASES
from tests.design_lint_rule_selector_cases_schematic import SCHEMATIC_RULE_NODE_CASES

RULE_NODE_CASES = (
    *BUS_RULE_NODE_CASES,
    *CONNECTOR_RULE_NODE_CASES,
    *PCB_RULE_NODE_CASES,
    *COMPONENT_RULE_NODE_CASES,
    *POWER_RULE_NODE_CASES,
    *NET_RULE_NODE_CASES,
    *SCHEMATIC_RULE_NODE_CASES,
)
