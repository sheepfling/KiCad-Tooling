"""Reconciliation identifies expired rule decisions explicitly."""

import pytest

from kicad_tooling.hwrepo.design_lint import (
    evaluate,
    reconcile_design_lint_reports,
    reconciliation_text,
)
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from tests.design_lint_fixtures import coach, i2c_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.catalog_lint]


def test_expiring_rule_override_is_reported_in_reconciliation() -> None:
    observed = i2c_netlist(pullups=())
    override = DesignLintRuleOverride(
        rule_id="bus.i2c_missing_pullup",
        mode="off",
        reason="Synthetic temporary review",
        valid_through="2026-12-18",
    )

    def report(day: str):
        return evaluate(
            "synthetic-expiry",
            coach(observed).model_copy(
                update={
                    "project_id": "synthetic-expiry",
                    "source_hashes": {"synthetic.kicad_sch": "a" * 64},
                }
            ),
            DesignLintPolicy(review_date=day, rules=(override,)),
        )

    before = report("2026-12-18")
    after = report("2026-12-19")
    assert before.expired_rule_overrides == ()
    assert after.expired_rule_overrides == (override,)
    result = reconcile_design_lint_reports(before, after)
    assert result.status == "REVIEW"
    assert "Expired project rule overrides changed" in result.context_changes
    assert result.baseline_expired_rule_overrides == ()
    assert result.current_expired_rule_overrides == (override,)
    assert "Expired current override: bus.i2c_missing_pullup" in reconciliation_text(result)
    assert not result.build_authorized
