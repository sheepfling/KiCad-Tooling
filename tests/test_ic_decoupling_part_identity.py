"""Exact reviewed capacitor identity for mapped IC decoupling."""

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
@pytest.mark.parametrize("part_id", ("CAP-100N", "CAP-OTHER", None))
def test_reviewed_capacitor_identity(part_id: str | None) -> None:
    mapping = ic_decoupling_map()
    (requirement,) = mapping.requirements
    capacitor = requirement.capacitors[0].model_copy(update={"expected_part_id": "CAP-100N"})
    requirement = requirement.model_copy(update={"capacitors": (capacitor,)})
    mapping = mapping.model_copy(update={"requirements": (requirement,)})
    observed = ic_decoupling_netlist(("100nF",))
    component = observed.components["C1"].model_copy(update={"part_id": part_id})
    observed = observed.model_copy(update={"components": {**observed.components, "C1": component}})
    review = review_ic_decoupling_requirement(observed, requirement)
    report = evaluate(
        "synthetic-identity", coach(observed), DesignLintPolicy(ic_decoupling_map=mapping)
    )
    findings = [item for item in report.findings if item.rule_id == RULE]
    if part_id == "CAP-100N":
        assert not review.issues
        assert ic_decoupling_total_pf(review) == 100_000
        assert not findings
    else:
        assert any("PART_ID" in issue for issue in review.issues)
        assert ic_decoupling_total_pf(review) is None
        assert len(findings) == 1
        assert findings[0].mode == "review"


@pytest.mark.design_lint_rule(rule_id=RULE)
@pytest.mark.parametrize("part_id", ("IC-123", "IC-OTHER", None))
def test_reviewed_ic_identity(part_id: str | None) -> None:
    mapping = ic_decoupling_map()
    (requirement,) = mapping.requirements
    requirement = requirement.model_copy(update={"expected_ic_part_id": "IC-123"})
    mapping = mapping.model_copy(update={"requirements": (requirement,)})
    observed = ic_decoupling_netlist(("100nF",))
    component = observed.components["U1"].model_copy(update={"part_id": part_id})
    observed = observed.model_copy(update={"components": {**observed.components, "U1": component}})
    review = review_ic_decoupling_requirement(observed, requirement)
    report = evaluate(
        "synthetic-ic-identity", coach(observed), DesignLintPolicy(ic_decoupling_map=mapping)
    )
    findings = [item for item in report.findings if item.rule_id == RULE]
    assert len(findings) == int(part_id != "IC-123")
    if findings:
        assert findings[0].mode == "review"
        assert any("U1 PART_ID" in issue for issue in review.issues)
        assert ic_decoupling_total_pf(review) is None
    else:
        assert ic_decoupling_total_pf(review) == 100_000
