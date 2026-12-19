"""Saved reports retain exact ignore decisions and expiry evidence."""

import pytest

from kicad_tooling.hwrepo.design_lint import candidates, evaluate, fingerprint
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintIgnore
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from tests.design_lint_fixtures import coach, i2c_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint]


def test_saved_ignore_requires_matching_active_decision() -> None:
    observed = i2c_netlist(pullups=())
    candidate = next(
        item for item in candidates(observed) if item.rule_id == "bus.i2c_missing_pullup"
    )
    decision = DesignLintIgnore(
        rule_id=candidate.rule_id,
        fingerprint=fingerprint(candidate),
        reason="Synthetic review",
        valid_through="2026-12-18",
    )
    report = evaluate(
        "synthetic",
        coach(observed),
        DesignLintPolicy(review_date="2026-12-18", ignores=(decision,)),
    )
    assert report.policy_ignores == (decision,)
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report
    data = report.model_dump()
    for changes in (
        {"policy_ignores": None},
        {"policy_ignores": ()},
        {"review_date": "2026-12-19"},
        {"policy_ignores": (decision.model_copy(update={"reason": "Changed"}),)},
    ):
        with pytest.raises(ValueError, match="[Ii]gnore"):
            DesignLintReport.model_validate({**data, **changes})
