"""Exact reviewed capacitor pin functions for mapped IC decoupling."""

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
@pytest.mark.parametrize(
    "functions, valid",
    ((("+", "-"), True), (("-", "+"), False), (("+", None), False)),
)
def test_reviewed_capacitor_polarity(functions: tuple[str | None, str | None], valid: bool) -> None:
    mapping = ic_decoupling_map()
    requirement = mapping.requirements[0]
    cap = requirement.capacitors[0].model_copy(
        update={"expected_power_function": "+", "expected_return_function": "-"}
    )
    requirement = requirement.model_copy(update={"capacitors": (cap,)})
    mapping = mapping.model_copy(update={"requirements": (requirement,)})
    observed = ic_decoupling_netlist(("100nF",))
    pins = dict(observed.pin_functions)
    for pin, function in zip(("C1.1", "C1.2"), functions, strict=True):
        if function is None:
            pins.pop(pin, None)
        else:
            pins[pin] = function
    observed = observed.model_copy(update={"pin_functions": pins})
    review = review_ic_decoupling_requirement(observed, requirement)
    report = evaluate("synthetic", coach(observed), DesignLintPolicy(ic_decoupling_map=mapping))
    findings = [item for item in report.findings if item.rule_id == RULE]
    assert len(findings) == int(not valid)
    assert ic_decoupling_total_pf(review) == (100_000 if valid else None)
    if findings:
        assert findings[0].mode == "review"
        assert any("C1.2 function" in issue for issue in review.issues)
