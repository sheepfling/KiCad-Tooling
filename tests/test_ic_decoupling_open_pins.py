"""Native open-pin evidence invalidates mapped decoupling connectivity."""

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_ic_decoupling_candidate_evidence import (
    ic_decoupling_total_pf,
    review_ic_decoupling_requirement,
)
from kicad_tooling.hwrepo.models import DesignLintPolicy
from tests.design_lint_fixtures import coach
from tests.design_lint_fixtures.ic_decoupling import ic_decoupling_map, ic_decoupling_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]
RULE = "power.ic_decoupling_below_project_minimum"


@pytest.mark.design_lint_rule(rule_id=RULE)
@pytest.mark.parametrize("pin", ("U1.1", "U1.2", "C1.1", "C1.2"))
def test_explicitly_open_mapped_pin_cannot_count_as_connected(pin: str) -> None:
    mapping = ic_decoupling_map()
    requirement = mapping.requirements[0].model_copy(update={"return_pin": "U1.2"})
    mapping = mapping.model_copy(update={"requirements": (requirement,)})
    observed = ic_decoupling_netlist()
    observed = observed.model_copy(update={"unconnected_nets": {"open": (pin,)}})
    review = review_ic_decoupling_requirement(observed, requirement)
    assert any(pin in issue for issue in review.issues)
    assert ic_decoupling_total_pf(review) is None
    report = evaluate(
        "synthetic-open", coach(observed), DesignLintPolicy(ic_decoupling_map=mapping)
    )
    assert any(finding.rule_id == RULE for finding in report.findings)


@pytest.mark.design_lint_rule(rule_id=RULE)
def test_unrelated_open_pin_does_not_invalidate_decoupling():
    requirement = ic_decoupling_map().requirements[0]
    observed = ic_decoupling_netlist().model_copy(update={"unconnected_nets": {"open": ("U9.1",)}})
    review = review_ic_decoupling_requirement(observed, requirement)
    assert not review.issues
    assert ic_decoupling_total_pf(review) is not None


@pytest.mark.design_lint_rule(rule_id=RULE)
@pytest.mark.parametrize("reference", ("U1", "C1"))
def test_inconsistent_native_inventory_cannot_establish_decoupling(reference: str) -> None:
    observed = ic_decoupling_netlist()
    inventories = dict(observed.component_pin_numbers)
    inventories[reference] = ("1", "2", "2")
    observed = observed.model_copy(update={"component_pin_numbers": inventories})
    review = review_ic_decoupling_requirement(observed, ic_decoupling_map().requirements[0])
    assert any("inconsistent native pin evidence" in issue for issue in review.issues)
    assert ic_decoupling_total_pf(review) is None


@pytest.mark.design_lint_rule(rule_id=RULE)
def test_repeated_native_assignment_cannot_establish_decoupling() -> None:
    observed = ic_decoupling_netlist()
    nets = dict(observed.nets)
    nets["+3V3"] = (*nets["+3V3"], "C1.1")
    observed = observed.model_copy(update={"nets": nets})
    review = review_ic_decoupling_requirement(observed, ic_decoupling_map().requirements[0])
    assert any("C1.1" in issue for issue in review.issues)
    assert ic_decoupling_total_pf(review) is None


@pytest.mark.design_lint_rule(rule_id=RULE)
def test_partial_capacitor_inventory_cannot_establish_two_pin_identity() -> None:
    observed = ic_decoupling_netlist(("100nF",))
    observed = observed.model_copy(update={"complete_symbol_inventories": ("U1",)})
    review = review_ic_decoupling_requirement(observed, ic_decoupling_map().requirements[0])
    assert any("C1 lacks a complete native pin inventory" in issue for issue in review.issues)
    assert ic_decoupling_total_pf(review) is None
