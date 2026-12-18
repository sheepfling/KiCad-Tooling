"""A tiny capacitance deficit must survive the mapped-bank calculation."""

from decimal import Decimal, localcontext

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
@pytest.mark.parametrize("deficit", (False, True))
def test_exact_capacitance_boundary(deficit):
    mapping = ic_decoupling_map()
    observed = ic_decoupling_netlist(("99." + "9" * 110 + "nF" if deficit else "100nF",))
    with localcontext() as context:
        context.prec = 4
        review = review_ic_decoupling_requirement(observed, mapping.requirements[0])
        total = ic_decoupling_total_pf(review)
        report = evaluate("synthetic", coach(observed), DesignLintPolicy(ic_decoupling_map=mapping))
    assert total is not None
    assert (total < Decimal(100_000)) == deficit
    assert any(finding.rule_id == RULE for finding in report.findings) == deficit
