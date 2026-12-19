"""Policy decision ordering does not change reconciliation meaning."""

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate, reconcile_design_lint_reports
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintIgnore, DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from tests.design_lint_fixtures import coach, i2c_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint]


def test_reordered_policy_records_do_not_change_reconciliation_context() -> None:
    observed = i2c_netlist(pullups=())
    source = coach(observed).model_copy(
        update={"project_id": "synthetic-order", "source_hashes": {"synthetic.kicad_sch": "a" * 64}}
    )
    rules = tuple(
        DesignLintRuleOverride(
            rule_id=rule, mode="off", reason="Synthetic", valid_through="2026-12-18"
        )
        for rule in ("bus.i2c_missing_pullup", "schematic.net_label_typo")
    )
    ignores = tuple(
        DesignLintIgnore(
            rule_id="bus.i2c_missing_pullup",
            fingerprint=char * 64,
            reason="Synthetic",
            valid_through="2026-12-18",
        )
        for char in ("a", "b")
    )
    before = evaluate(
        "synthetic-order",
        source,
        DesignLintPolicy(review_date="2026-12-19", rules=rules, ignores=ignores),
    )
    after = evaluate(
        "synthetic-order",
        source,
        DesignLintPolicy(review_date="2026-12-19", rules=rules[::-1], ignores=ignores[::-1]),
    )
    result = reconcile_design_lint_reports(before, after)
    assert "Project rule overrides changed" not in result.context_changes
    assert "Expired project rule overrides changed" not in result.context_changes
    assert "Stale exact-ignore records changed" not in result.context_changes
    assert "Ignore review date or expired records changed" not in result.context_changes
