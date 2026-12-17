"""Retained optocoupler joins must agree with native connectivity."""

import pytest

from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_connectivity_snapshot import capture_connectivity_snapshot
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_report_optocoupler_join import (
    validate_optocoupler_join_findings,
)
from tests.design_lint_fixtures.optocoupler_join import optocoupler_netlist

RULE_ID = "component.optocoupler_sides_share_net"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_retained_join_rejects_changed_net_and_pin_roles():
    observed = optocoupler_netlist()
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic",
        observed=observed,
        netlist_sha256="a" * 64,
    )
    finding = next(
        f for f in evaluate("synthetic", coach, DesignLintPolicy()).findings if f.rule_id == RULE_ID
    )
    snapshot = capture_connectivity_snapshot(
        "synthetic", observed, {"source.kicad_sch": "b" * 64}, "a" * 64, "10.0.0", "synthetic"
    )
    validate_optocoupler_join_findings(snapshot, (finding,))
    for key, value, error in (
        ("net", ("OTHER",), "native connectivity"),
        ("led_pins", ("U1.3",), "supported sides"),
    ):
        bad = finding.model_copy(update={"evidence": {**finding.evidence, key: value}})
        with pytest.raises(ValueError, match=error):
            validate_optocoupler_join_findings(snapshot, (bad,))
    with pytest.raises(ValueError, match="unique component nets"):
        validate_optocoupler_join_findings(snapshot, (finding, finding))
