"""Saved findings cannot silently change their catalog policy mode."""

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from tests.design_lint_fixtures import coach, i2c_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize("expired", (False, True))
def test_saved_mode_requires_catalog_or_active_override(expired: bool) -> None:
    rule = DesignLintRuleOverride(
        rule_id="bus.i2c_missing_pullup", mode="off", reason="Synthetic", valid_through="2026-12-18"
    )
    policy = DesignLintPolicy(review_date="2026-12-19" if expired else "2026-12-18", rules=(rule,))
    report = evaluate("synthetic", coach(i2c_netlist(pullups=())), policy)
    data = report.model_dump()
    finding = next(item for item in data["findings"] if item["rule_id"] == rule.rule_id)
    finding.update(mode="block", disposition="OPEN", reason=None)
    with pytest.raises(ValueError, match="mode must match|mode and off reason"):
        DesignLintReport.model_validate(data)
