"""Exercise policy decisions for net-class assignment review evidence."""

from typing import Literal

import pytest

from kicad_tooling.hwrepo.design_lint_candidate_aggregation import fingerprint
from kicad_tooling.hwrepo.design_lint_finding_disposition import resolve_candidate_dispositions
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintIgnore, DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_types import Candidate

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.netclass_assignment_net_unobserved"),
]

RULE = "pcb.netclass_assignment_net_unobserved"


@pytest.mark.parametrize("mode", ["review", "block", "off", "ignore"])
def test_project_decisions_preserve_finding_evidence(
    mode: Literal["review", "block", "off", "ignore"],
) -> None:
    candidate = Candidate(RULE, "Synthetic assignment", "Review missing net", {"net": ("OLD",)})
    key = fingerprint(candidate)
    overrides = (
        {}
        if mode == "ignore"
        else {RULE: DesignLintRuleOverride(rule_id=RULE, mode=mode, reason="Synthetic decision")}
    )
    ignores = (
        {}
        if mode != "ignore"
        else {key: DesignLintIgnore(rule_id=RULE, fingerprint=key, reason="Synthetic exception")}
    )
    result = resolve_candidate_dispositions(
        (candidate,), {RULE: "review"}, overrides, ignores, None
    )
    (finding,) = result.findings
    assert finding.evidence == candidate.evidence
    assert finding.fingerprint == key
    assert finding.disposition == {"off": "RULE_OFF", "ignore": "IGNORED"}.get(mode, "OPEN")
    assert finding.mode == ("review" if mode == "ignore" else mode)
