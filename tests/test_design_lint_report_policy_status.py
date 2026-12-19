"""Saved PASS reports cannot hide unresolved policy decisions."""

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintIgnore, DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from tests.design_lint_fixtures import coach, i2c_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.catalog_lint]


@pytest.mark.parametrize("field", ("stale_ignores", "expired_ignores", "expired_rule_overrides"))
def test_passing_report_rejects_unresolved_policy(field: str) -> None:
    observed = i2c_netlist(pullups=("SDA", "SCL"))
    report = evaluate("synthetic-i2c-addresses", coach(observed), DesignLintPolicy())
    decision = (
        DesignLintRuleOverride(rule_id="bus.i2c_missing_pullup", mode="off", reason="Synthetic")
        if field == "expired_rule_overrides"
        else DesignLintIgnore(
            rule_id="bus.i2c_missing_pullup", fingerprint="a" * 64, reason="Synthetic"
        )
    )
    data = report.model_dump()
    data.update(status="PASS", findings=())
    data[field] = (decision.model_dump(),)
    with pytest.raises(ValueError, match="PASS.*unresolved policy decisions"):
        DesignLintReport.model_validate(data)
