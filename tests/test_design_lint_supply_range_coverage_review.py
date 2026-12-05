"""Review fitted ICs when no supply operating-range map is authored."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_power_supply_range_coverage_context import (
    supply_range_context_from_policy,
)
from kicad_tooling.hwrepo.design_lint_power_supply_range_coverage_models import (
    SupplyRangeCoverageConfiguration,
)
from kicad_tooling.hwrepo.design_lint_power_supply_range_coverage_review import (
    supply_range_map_configuration_candidates,
)
from tests.design_lint_fixtures.component_supply_voltage_ranges import (
    supply_range_map,
    supply_range_map_coverage_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]

RULE_ID = "power.component_supply_range_map_unconfigured"
POLICY_PATH = "projects/synthetic/tests/contract.json"
POLICY_SHA256 = "b" * 64
NETLIST_SHA256 = "a" * 64


def _configuration(policy: DesignLintPolicy) -> SupplyRangeCoverageConfiguration:
    return supply_range_context_from_policy(policy, POLICY_PATH, POLICY_SHA256, NETLIST_SHA256)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_missing_range_map_prompts_for_fitted_ic_inputs() -> None:
    candidates = supply_range_map_configuration_candidates(
        supply_range_map_coverage_netlist(), _configuration(DesignLintPolicy())
    )

    assert tuple(item.subject for item in candidates) == (
        "U1: IC supply-range coverage is not configured",
        "U3: IC supply-range coverage is not configured",
    )
    assert tuple(item.evidence["native_power_input_pins"] for item in candidates) == (
        ("U1.1", "U1.2"),
        ("U3.1", "U3.2"),
    )
    assert all(item.rule_id == RULE_ID for item in candidates)
    assert all(item.evidence["design_lint_policy_path"] == (POLICY_PATH,) for item in candidates)
    assert all(
        item.evidence["design_lint_policy_sha256"] == (POLICY_SHA256,) for item in candidates
    )
    assert all(item.evidence["native_netlist_sha256"] == (NETLIST_SHA256,) for item in candidates)
    assert all("does not infer an expected voltage" in item.message for item in candidates)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_authored_map_suppresses_only_the_unconfigured_prompt() -> None:
    policy = DesignLintPolicy(component_supply_voltage_range_map=supply_range_map())
    configuration = _configuration(policy)

    assert configuration.status == "configured"
    assert not supply_range_map_configuration_candidates(
        supply_range_map_coverage_netlist(), configuration
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_missing_power_types_prompt_only_when_inventory_is_incomplete() -> None:
    observed = supply_range_map_coverage_netlist()
    complete_non_power_inventory = observed.model_copy(
        update={"pin_electrical_types": {pin: "passive" for pin in observed.pin_electrical_types}}
    )
    candidates = supply_range_map_configuration_candidates(
        complete_non_power_inventory, _configuration(DesignLintPolicy())
    )

    assert candidates == ()


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_inventory_gaps_remain_visible_without_power_input_metadata() -> None:
    observed = supply_range_map_coverage_netlist()
    incomplete = observed.model_copy(
        update={
            "pin_electrical_types": {
                pin: kind for pin, kind in observed.pin_electrical_types.items() if pin != "U3.1"
            }
        }
    )

    candidates = supply_range_map_configuration_candidates(
        incomplete, _configuration(DesignLintPolicy())
    )

    assert tuple(item.evidence["reference"] for item in candidates) == (("U1",), ("U3",))
    assert candidates[1].evidence["native_power_input_pins"] == ("U3.2",)
    assert candidates[1].evidence["native_pin_inventory_issues"] != ("none",)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_findings_are_stable_under_component_and_pin_ordering() -> None:
    observed = supply_range_map_coverage_netlist()
    reversed_observed = observed.model_copy(
        update={
            "components": dict(reversed(tuple(observed.components.items()))),
            "pin_electrical_types": dict(reversed(tuple(observed.pin_electrical_types.items()))),
            "component_pin_numbers": dict(reversed(tuple(observed.component_pin_numbers.items()))),
        }
    )
    configuration = _configuration(DesignLintPolicy())

    first = supply_range_map_configuration_candidates(observed, configuration)
    second = supply_range_map_configuration_candidates(reversed_observed, configuration)

    assert tuple(
        (item.rule_id, item.subject, item.message, dict(item.evidence)) for item in first
    ) == tuple((item.rule_id, item.subject, item.message, dict(item.evidence)) for item in second)
