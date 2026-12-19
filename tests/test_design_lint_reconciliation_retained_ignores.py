"""Reconciliation preserves both sides' exact policy decisions."""

import pytest

from kicad_tooling.hwrepo.design_lint import candidates, evaluate, fingerprint
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintIgnore
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_reconciliation import reconcile_design_lint_reports
from kicad_tooling.hwrepo.design_lint_reconciliation_models import DesignLintReconciliationReport
from tests.design_lint_fixtures import coach, i2c_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint]


def test_reconciliation_retains_exact_ignore_and_rejects_changed_reason() -> None:
    observed = i2c_netlist(pullups=())
    candidate = next(
        item for item in candidates(observed) if item.rule_id == "bus.i2c_missing_pullup"
    )
    ignore = DesignLintIgnore(
        rule_id=candidate.rule_id,
        fingerprint=fingerprint(candidate),
        reason="Synthetic review",
        valid_through="2026-12-18",
    )
    reports = tuple(
        evaluate("synthetic", coach(observed), DesignLintPolicy(review_date=day, ignores=(ignore,)))
        for day in ("2026-12-18", "2026-12-19")
    )
    result = reconcile_design_lint_reports(*reports)
    assert result.baseline_policy_ignores == result.current_policy_ignores == (ignore,)
    payload = result.model_dump()
    payload["baseline_policy_ignores"] = (ignore.model_copy(update={"reason": "Changed"}),)
    with pytest.raises(ValueError, match="Ignored finding"):
        DesignLintReconciliationReport.model_validate(payload)
