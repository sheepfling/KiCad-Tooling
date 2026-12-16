"""Bind a mapped decoupling requirement to the reviewed native supply function."""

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
@pytest.mark.parametrize("function, valid", (("VDD", True), ("VDDIO", False), (None, False)))
def test_reviewed_supply_function(function: str | None, valid: bool) -> None:
    mapping = ic_decoupling_map()
    requirement = mapping.requirements[0].model_copy(update={"expected_power_function": "VDD"})
    mapping = mapping.model_copy(update={"requirements": (requirement,)})
    observed = ic_decoupling_netlist(("100nF",))
    functions = dict(observed.pin_functions)
    if function is None:
        functions.pop("U1.1")
    else:
        functions["U1.1"] = function
    observed = observed.model_copy(update={"pin_functions": functions})
    review = review_ic_decoupling_requirement(observed, requirement)
    report = evaluate("synthetic", coach(observed), DesignLintPolicy(ic_decoupling_map=mapping))
    findings = [item for item in report.findings if item.rule_id == RULE]
    assert len(findings) == int(not valid)
    assert ic_decoupling_total_pf(review) == (100_000 if valid else None)
    if findings:
        assert any("U1.1 function" in issue for issue in review.issues)
